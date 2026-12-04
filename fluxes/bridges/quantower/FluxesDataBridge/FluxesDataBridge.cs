// FLUXES - passerelle de DONNEES Quantower -> FLUXES (Python), en boucle locale uniquement.
//
// Role : pour UN symbole (ES ou MES), transmettre a FLUXES ce que l'API Quantower expose :
//   * chaque transaction (Symbol.NewLast) : prix, quantite, AggressorFlag, TradeId, TickDirection ;
//   * chaque meilleur bid/ask (Symbol.NewQuote) ;
//   * chaque mise a jour du carnet (Symbol.NewLevel2) : increments Level2Quote et instantanes DOMQuote ;
//   * a intervalle regulier, le carnet agrege par prix de Quantower
//     (DepthOfMarket.GetDepthOfMarketAggregatedCollections, AggregateMethod.ByPriceLVL) ;
//   * chaque seconde, un battement de coeur avec l'etat de la connexion Quantower et les compteurs.
// Les valeurs sont transmises telles que Quantower les fournit : rien n'est complete ni estime ici.
// La profondeur REELLE, la nature MBP/MBO et la coherence des horodatages sont mesurees cote
// FLUXES (fluxes quantower recette), jamais supposees.
//
// Ce que ce code ne fait JAMAIS : envoyer, modifier ou annuler un ordre, ouvrir ou fermer une
// position, lire un compte. Il n'a aucune entree "Account". Le test
// tests/safety/test_quantower_bridge_safety.py verifie statiquement l'absence de toute API d'ordre.
//
// Transport : lignes JSON (UTF-8, une par message) vers 127.0.0.1:<port>, ou ecoute FLUXES.
// Seule l'adresse de boucle locale est utilisee : aucune donnee ne quitte le PC.

using System;
using System.Collections;
using System.Collections.Concurrent;
using System.Collections.Generic;
using System.Diagnostics;
using System.Globalization;
using System.IO;
using System.Net;
using System.Net.Sockets;
using System.Reflection;
using System.Text;
using System.Threading;
using TradingPlatform.BusinessLayer;
using TradingPlatform.BusinessLayer.Integration;

namespace FluxesDataBridge
{
    public sealed class FluxesDataBridgeStrategy : Strategy, ICurrentSymbol
    {
        public const int ProtocolVersion = 1;
        public const string BridgeVersion = "0.1.0";
        private const int QueueCapacity = 500000;
        private const int HeartbeatPeriodMs = 1000;
        private const int ReconnectDelayMs = 1000;

        [InputParameter("Symbol", 0)]
        public Symbol CurrentSymbol { get; set; }

        [InputParameter("Port local FLUXES (127.0.0.1)", 1, minimum: 1024, maximum: 65535, increment: 1, decimalPlaces: 0)]
        public int Port { get; set; }

        [InputParameter("Niveaux de carnet demandes (MBP)", 2, minimum: 1, maximum: 50, increment: 1, decimalPlaces: 0)]
        public int LevelsRequested { get; set; }

        [InputParameter("Intervalle des instantanes de carnet (ms)", 3, minimum: 50, maximum: 10000, increment: 10, decimalPlaces: 0)]
        public int SnapshotIntervalMs { get; set; }

        public override string[] MonitoringConnectionsIds
        {
            get { return new string[] { this.CurrentSymbol != null ? this.CurrentSymbol.ConnectionId : null }; }
        }

        private readonly object publishGate = new object();
        private readonly Stopwatch clock = new Stopwatch();
        private BlockingCollection<string> queue;
        private Thread sender;
        private Timer heartbeat;
        private volatile bool running;
        private volatile bool clientConnected;
        private Symbol symbol;
        private Connection connection;
        private string sessionId;
        private string symbolName;
        private long seq;
        private long lastSnapshotMs = long.MinValue / 2;
        private long nTrade, nQuote, nLevel2, nDom, nMbp, nConn, nError;
        private long droppedNoClient, droppedQueueFull, lostOnWrite, sentLines, tcpConnects;
        private long lastErrorLogMs = long.MinValue / 2;
        private string lastError;

        public FluxesDataBridgeStrategy()
            : base()
        {
            this.Name = "FLUXES - passerelle de donnees";
            this.Description = "Transmet transactions, meilleur bid/ask et carnet d'un symbole a FLUXES (127.0.0.1). Aucun ordre.";
            this.Port = 47011;
            this.LevelsRequested = 10;
            this.SnapshotIntervalMs = 250;
        }

        // ------------------------------------------------------------------ cycle de vie
        protected override void OnRun()
        {
            if (this.CurrentSymbol != null && this.CurrentSymbol.State == BusinessObjectState.Fake)
                this.CurrentSymbol = Core.Instance.GetSymbol(this.CurrentSymbol.CreateInfo());

            if (this.CurrentSymbol == null)
            {
                this.Log("FLUXES : aucun symbole choisi. Selectionnez ES ou MES puis relancez.", StrategyLoggingLevel.Error);
                return;
            }

            this.StopStreaming();
            this.symbol = this.CurrentSymbol;
            this.symbolName = SafeString(this.symbol.Name);
            this.sessionId = Guid.NewGuid().ToString("N");
            this.connection = FindConnection(this.symbol.ConnectionId);
            this.ResetCounters();
            this.queue = new BlockingCollection<string>(QueueCapacity);
            this.clock.Restart();
            this.running = true;

            if (this.connection != null)
                this.connection.StateChanged += this.OnConnectionStateChanged;
            this.symbol.NewLast += this.OnNewLast;
            this.symbol.NewQuote += this.OnNewQuote;
            this.symbol.NewLevel2 += this.OnNewLevel2;

            this.sender = new Thread(this.SenderLoop) { IsBackground = true, Name = "FLUXES bridge sender" };
            this.sender.Start();
            this.heartbeat = new Timer(this.OnHeartbeat, null, HeartbeatPeriodMs, HeartbeatPeriodMs);

            this.Log(string.Format(CultureInfo.InvariantCulture,
                "FLUXES : passerelle demarree pour {0} vers 127.0.0.1:{1} (session {2}). Aucun ordre n'est possible.",
                this.symbolName, this.Port, this.sessionId), StrategyLoggingLevel.Info);
            if (this.connection == null)
                this.Log("FLUXES : connexion Quantower du symbole introuvable ; son etat ne sera pas transmis.", StrategyLoggingLevel.Error);
        }

        protected override void OnStop()
        {
            this.StopStreaming();
            base.OnStop();
        }

        protected override void OnRemove()
        {
            this.StopStreaming();
            base.OnRemove();
        }

        private void StopStreaming()
        {
            if (!this.running)
                return;
            this.running = false;

            Symbol s = this.symbol;
            if (s != null)
            {
                s.NewLast -= this.OnNewLast;
                s.NewQuote -= this.OnNewQuote;
                s.NewLevel2 -= this.OnNewLevel2;
            }
            Connection c = this.connection;
            if (c != null)
                c.StateChanged -= this.OnConnectionStateChanged;

            Timer t = this.heartbeat;
            this.heartbeat = null;
            if (t != null)
                t.Dispose();

            Thread th = this.sender;
            this.sender = null;
            if (th != null && !th.Join(3000))
                this.Log("FLUXES : l'envoi des derniers messages n'a pas pu etre termine en 3 s.", StrategyLoggingLevel.Error);

            this.Log(string.Format(CultureInfo.InvariantCulture,
                "FLUXES : passerelle arretee. Envoyes {0}, perdus sans client {1}, file pleine {2}, perte a l'ecriture {3}.",
                Interlocked.Read(ref this.sentLines), Interlocked.Read(ref this.droppedNoClient),
                Interlocked.Read(ref this.droppedQueueFull), Interlocked.Read(ref this.lostOnWrite)), StrategyLoggingLevel.Info);
        }

        private void ResetCounters()
        {
            lock (this.publishGate)
            {
                this.seq = 0;
                this.nTrade = this.nQuote = this.nLevel2 = this.nDom = this.nMbp = this.nConn = this.nError = 0;
                this.droppedNoClient = this.droppedQueueFull = this.lostOnWrite = this.sentLines = this.tcpConnects = 0;
                this.lastSnapshotMs = long.MinValue / 2;
                this.lastError = null;
            }
        }

        // ------------------------------------------------------------------ evenements Quantower
        private void OnNewLast(Symbol s, Last last)
        {
            if (!this.running || last == null)
                return;
            try
            {
                JsonLine j = this.Begin("trade");
                j.Num("px", last.Price);
                j.Num("sz", last.Size);
                j.Str("aggr", last.AggressorFlag.ToString());
                j.Str("tid", last.TradeId);
                j.Str("tdir", last.TickDirection.ToString());
                SourceTime(j, last);
                Interlocked.Increment(ref this.nTrade);
                this.Publish(j);
            }
            catch (Exception ex)
            {
                this.ReportError("trade", ex);
            }
        }

        private void OnNewQuote(Symbol s, Quote quote)
        {
            if (!this.running || quote == null)
                return;
            try
            {
                JsonLine j = this.Begin("quote");
                j.Num("bid", quote.Bid);
                j.Num("bsz", quote.BidSize);
                j.Num("ask", quote.Ask);
                j.Num("asz", quote.AskSize);
                SourceTime(j, quote);
                Interlocked.Increment(ref this.nQuote);
                this.Publish(j);
            }
            catch (Exception ex)
            {
                this.ReportError("quote", ex);
            }
        }

        private void OnNewLevel2(Symbol s, Level2Quote level2, DOMQuote dom)
        {
            if (!this.running)
                return;
            try
            {
                if (dom != null)
                {
                    JsonLine j = this.Begin("dom");
                    j.Level2Quotes("bids", dom.Bids);
                    j.Level2Quotes("asks", dom.Asks);
                    SourceTime(j, dom);
                    Interlocked.Increment(ref this.nDom);
                    this.Publish(j);
                }
                if (level2 != null)
                {
                    JsonLine j = this.Begin("l2");
                    j.Str("side", level2.PriceType.ToString());
                    j.Num("px", level2.Price);
                    j.Num("sz", level2.Size);
                    j.Bool("closed", level2.Closed);
                    j.Str("id", level2.Id);
                    j.Any("n", level2.NumberOrders);
                    j.Any("prio", level2.Priority);
                    j.Any("implied", level2.ImpliedSize);
                    SourceTime(j, level2);
                    Interlocked.Increment(ref this.nLevel2);
                    this.Publish(j);
                }
                this.MaybeSnapshot(s);
            }
            catch (Exception ex)
            {
                this.ReportError("level2", ex);
            }
        }

        // Carnet agrege par prix tel que Quantower le maintient. Lu dans le fil des evenements
        // Level2 (jamais depuis un autre fil), au plus une fois par SnapshotIntervalMs.
        private void MaybeSnapshot(Symbol s)
        {
            long now = this.clock.ElapsedMilliseconds;
            long previous = Interlocked.Read(ref this.lastSnapshotMs);
            if (now - previous < this.SnapshotIntervalMs)
                return;
            if (Interlocked.CompareExchange(ref this.lastSnapshotMs, now, previous) != previous)
                return;
            if (s == null || s.DepthOfMarket == null)
                return;

            DepthOfMarketAggregatedCollections book = s.DepthOfMarket.GetDepthOfMarketAggregatedCollections(new GetLevel2ItemsParameters
            {
                AggregateMethod = AggregateMethod.ByPriceLVL,
                LevelsCount = this.LevelsRequested,
                CalculateCumulative = false
            });
            if (book == null)
                return;

            JsonLine j = this.Begin("mbp");
            j.Int("req", this.LevelsRequested);
            j.Level2Items("bids", book.Bids);
            j.Level2Items("asks", book.Asks);
            Interlocked.Increment(ref this.nMbp);
            this.Publish(j);
        }

        private void OnConnectionStateChanged(object sender, ConnectionStateChangedEventArgs e)
        {
            if (!this.running)
                return;
            try
            {
                JsonLine j = this.Begin("conn");
                this.WriteConnection(j);
                Interlocked.Increment(ref this.nConn);
                this.Publish(j);
            }
            catch (Exception ex)
            {
                this.ReportError("conn", ex);
            }
        }

        private void OnHeartbeat(object state)
        {
            if (!this.running)
                return;
            try
            {
                JsonLine j = this.Begin("hb");
                this.WriteCounters(j);
                this.WriteConnection(j);
                j.Ticks("t_qt", Core.Instance.TimeUtils.DateTimeUtcNow);
                j.Int("queue", this.queue != null ? this.queue.Count : 0);
                j.Str("last_error", this.lastError);
                this.Publish(j);
            }
            catch (Exception ex)
            {
                this.ReportError("heartbeat", ex);
            }
        }

        // ------------------------------------------------------------------ publication
        private JsonLine Begin(string type)
        {
            JsonLine j = new JsonLine();
            j.Int("v", ProtocolVersion);
            j.Str("type", type);
            j.Str("sid", this.sessionId);
            j.Str("sym", this.symbolName);
            j.Int("tb", DateTime.UtcNow.Ticks);
            return j;
        }

        // Le numero de sequence est attribue sous verrou au moment de la mise en file : l'ordre des
        // numeros est donc l'ordre d'envoi, et TOUTE perte (pas de client, file pleine, ecriture
        // interrompue) apparait comme un trou de sequence cote FLUXES.
        private void Publish(JsonLine j)
        {
            lock (this.publishGate)
            {
                this.seq++;
                string line = j.Finish(this.seq);
                if (!this.clientConnected)
                {
                    this.droppedNoClient++;
                    return;
                }
                if (!this.queue.TryAdd(line))
                    this.droppedQueueFull++;
            }
        }

        private void WriteCounters(JsonLine j)
        {
            j.Int("n_trade", Interlocked.Read(ref this.nTrade));
            j.Int("n_quote", Interlocked.Read(ref this.nQuote));
            j.Int("n_l2", Interlocked.Read(ref this.nLevel2));
            j.Int("n_dom", Interlocked.Read(ref this.nDom));
            j.Int("n_mbp", Interlocked.Read(ref this.nMbp));
            j.Int("n_conn", Interlocked.Read(ref this.nConn));
            j.Int("n_err", Interlocked.Read(ref this.nError));
            j.Int("drop_noclient", Interlocked.Read(ref this.droppedNoClient));
            j.Int("drop_full", Interlocked.Read(ref this.droppedQueueFull));
            j.Int("lost_write", Interlocked.Read(ref this.lostOnWrite));
            j.Int("sent", Interlocked.Read(ref this.sentLines));
            j.Int("tcp_connects", Interlocked.Read(ref this.tcpConnects));
        }

        private void WriteConnection(JsonLine j)
        {
            Connection c = this.connection;
            j.Bool("conn_found", c != null);
            if (c == null)
                return;
            j.Str("conn_state", c.State.ToString());
            j.Str("conn_name", c.Name);
            j.Str("conn_vendor", c.VendorName);
            j.Any("conn_ping", c.PingTime);
        }

        private string BuildHello()
        {
            Symbol s = this.symbol;
            JsonLine j = new JsonLine();
            j.Int("v", ProtocolVersion);
            j.Str("type", "hello");
            j.Str("sid", this.sessionId);
            j.Str("sym", this.symbolName);
            j.Int("tb", DateTime.UtcNow.Ticks);
            j.Str("bridge_version", BridgeVersion);
            j.Str("quantower_version", Core.Instance.CurrentVersion != null ? Core.Instance.CurrentVersion.ToString() : null);
            j.Str("runtime", System.Runtime.InteropServices.RuntimeInformation.FrameworkDescription);
            j.Any("sym_id", s != null ? s.Id : null);
            j.Any("sym_root", s != null ? (object)s.Root : null);
            j.Any("sym_description", s != null ? s.Description : null);
            j.Str("sym_exchange", s != null && s.Exchange != null ? s.Exchange.ToString() : null);
            j.Any("sym_expiration", s != null ? (object)s.ExpirationDate : null);
            j.Any("sym_tick_size", s != null ? (object)s.TickSize : null);
            j.Int("levels_requested", this.LevelsRequested);
            j.Int("snapshot_interval_ms", this.SnapshotIntervalMs);
            j.Num("clock_resolution_us", MeasureClockResolutionMicroseconds());
            j.Bool("stopwatch_high_resolution", Stopwatch.IsHighResolution);
            this.WriteConnection(j);
            this.WriteCounters(j);
            // A partir d'ici les messages sont mis en file : le premier portera seq_next.
            lock (this.publishGate)
            {
                this.clientConnected = true;
                j.Int("seq_next", this.seq + 1);
            }
            return j.Close();
        }

        private string BuildBye()
        {
            JsonLine j = this.Begin("bye");
            this.WriteCounters(j);
            this.WriteConnection(j);
            lock (this.publishGate)
            {
                this.seq++;
                return j.Finish(this.seq);
            }
        }

        // ------------------------------------------------------------------ envoi TCP local
        private void SenderLoop()
        {
            UTF8Encoding utf8 = new UTF8Encoding(false);
            bool announcedWaiting = false;
            while (this.running)
            {
                TcpClient client = null;
                try
                {
                    client = new TcpClient(AddressFamily.InterNetwork);
                    client.NoDelay = true;
                    IAsyncResult pending = client.BeginConnect(IPAddress.Loopback, this.Port, null, null);
                    if (!pending.AsyncWaitHandle.WaitOne(1000))
                        throw new TimeoutException("connexion locale trop lente");
                    client.EndConnect(pending);
                }
                catch (Exception)
                {
                    if (client != null)
                        client.Close();
                    if (!announcedWaiting)
                    {
                        this.Log(string.Format(CultureInfo.InvariantCulture,
                            "FLUXES : en attente du recepteur FLUXES sur 127.0.0.1:{0} (lancez fluxes quantower recette).", this.Port),
                            StrategyLoggingLevel.Info);
                        announcedWaiting = true;
                    }
                    SleepWhileRunning(ReconnectDelayMs);
                    continue;
                }

                announcedWaiting = false;
                Interlocked.Increment(ref this.tcpConnects);
                try
                {
                    using (client)
                    using (NetworkStream stream = client.GetStream())
                    using (StreamWriter writer = new StreamWriter(stream, utf8, 1 << 16))
                    {
                        writer.NewLine = "\n";
                        writer.WriteLine(this.BuildHello());
                        writer.Flush();
                        this.Log("FLUXES : recepteur FLUXES connecte.", StrategyLoggingLevel.Info);
                        this.Pump(writer);
                        if (!this.running)
                        {
                            lock (this.publishGate)
                            {
                                this.clientConnected = false;
                            }
                            this.Drain(writer);
                            writer.WriteLine(this.BuildBye());
                            writer.Flush();
                        }
                    }
                }
                catch (Exception ex)
                {
                    Interlocked.Increment(ref this.lostOnWrite);
                    this.lastError = "envoi : " + ex.GetType().Name;
                    this.Log("FLUXES : liaison avec le recepteur perdue (" + ex.GetType().Name + "). Reconnexion automatique.",
                        StrategyLoggingLevel.Error);
                }
                finally
                {
                    // Ce qui reste en file n'a pas ete transmis : compte comme perdu, et la file
                    // repart vide pour la liaison suivante (pas de messages anciens apres un hello).
                    long notSent = this.CloseGate();
                    if (notSent > 0)
                        Interlocked.Add(ref this.lostOnWrite, notSent);
                }
            }
        }

        private long CloseGate()
        {
            long discarded = 0;
            lock (this.publishGate)
            {
                this.clientConnected = false;
                string ignored;
                while (this.queue.TryTake(out ignored))
                    discarded++;
            }
            return discarded;
        }

        private void Pump(StreamWriter writer)
        {
            string line;
            while (this.running)
            {
                if (!this.queue.TryTake(out line, 200))
                    continue;
                writer.WriteLine(line);
                Interlocked.Increment(ref this.sentLines);
                int batch = 0;
                while (batch < 10000 && this.queue.TryTake(out line))
                {
                    writer.WriteLine(line);
                    Interlocked.Increment(ref this.sentLines);
                    batch++;
                }
                writer.Flush();
            }
        }

        private void Drain(StreamWriter writer)
        {
            string line;
            while (this.queue.TryTake(out line))
            {
                writer.WriteLine(line);
                Interlocked.Increment(ref this.sentLines);
            }
        }

        private void SleepWhileRunning(int milliseconds)
        {
            int slept = 0;
            while (this.running && slept < milliseconds)
            {
                Thread.Sleep(50);
                slept += 50;
            }
        }

        private void ReportError(string where, Exception ex)
        {
            Interlocked.Increment(ref this.nError);
            this.lastError = where + " : " + ex.GetType().Name + " : " + ex.Message;
            long now = this.clock.ElapsedMilliseconds;
            if (now - Interlocked.Read(ref this.lastErrorLogMs) >= 10000)
            {
                Interlocked.Exchange(ref this.lastErrorLogMs, now);
                this.Log("FLUXES : erreur " + this.lastError, StrategyLoggingLevel.Error);
            }
        }

        protected override List<StrategyMetric> OnGetMetrics()
        {
            List<StrategyMetric> result = base.OnGetMetrics() ?? new List<StrategyMetric>();
            result.Add(new StrategyMetric() { Name = "Recepteur FLUXES connecte", FormattedValue = this.clientConnected ? "oui" : "non" });
            result.Add(new StrategyMetric() { Name = "Transactions", FormattedValue = Interlocked.Read(ref this.nTrade).ToString(CultureInfo.InvariantCulture) });
            result.Add(new StrategyMetric() { Name = "Bid/ask", FormattedValue = Interlocked.Read(ref this.nQuote).ToString(CultureInfo.InvariantCulture) });
            result.Add(new StrategyMetric() { Name = "Carnet (increments)", FormattedValue = Interlocked.Read(ref this.nLevel2).ToString(CultureInfo.InvariantCulture) });
            result.Add(new StrategyMetric() { Name = "Carnet (instantanes)", FormattedValue = Interlocked.Read(ref this.nMbp).ToString(CultureInfo.InvariantCulture) });
            result.Add(new StrategyMetric() { Name = "Messages envoyes", FormattedValue = Interlocked.Read(ref this.sentLines).ToString(CultureInfo.InvariantCulture) });
            result.Add(new StrategyMetric() { Name = "Perdus (sans recepteur)", FormattedValue = Interlocked.Read(ref this.droppedNoClient).ToString(CultureInfo.InvariantCulture) });
            result.Add(new StrategyMetric() { Name = "Perdus (file pleine)", FormattedValue = Interlocked.Read(ref this.droppedQueueFull).ToString(CultureInfo.InvariantCulture) });
            result.Add(new StrategyMetric() { Name = "Erreurs", FormattedValue = Interlocked.Read(ref this.nError).ToString(CultureInfo.InvariantCulture) });
            return result;
        }

        // ------------------------------------------------------------------ utilitaires
        // L'heure source d'un message Quantower (propriete "Time" de type DateTime, si elle existe)
        // est lue par reflexion : si elle n'existe pas sous ce nom, "ts" vaut null et FLUXES le
        // signale, au lieu d'un echec de compilation ou d'une heure inventee.
        private static readonly ConcurrentDictionary<Type, PropertyInfo> TimeProperties = new ConcurrentDictionary<Type, PropertyInfo>();

        private static PropertyInfo FindTimeProperty(Type type)
        {
            try
            {
                PropertyInfo p = type.GetProperty("Time", BindingFlags.Public | BindingFlags.Instance);
                return p != null && p.PropertyType == typeof(DateTime) && p.GetIndexParameters().Length == 0 ? p : null;
            }
            catch (AmbiguousMatchException)
            {
                foreach (PropertyInfo p in type.GetProperties(BindingFlags.Public | BindingFlags.Instance))
                {
                    if (p.Name == "Time" && p.PropertyType == typeof(DateTime) && p.GetIndexParameters().Length == 0 && p.DeclaringType == type)
                        return p;
                }
                return null;
            }
        }

        private static void SourceTime(JsonLine j, object message)
        {
            PropertyInfo p = TimeProperties.GetOrAdd(message.GetType(), FindTimeProperty);
            if (p == null)
            {
                j.Null("ts");
                j.Str("tk", "absent");
                return;
            }
            j.Ticks("ts", (DateTime)p.GetValue(message, null));
        }

        private static Connection FindConnection(string connectionId)
        {
            if (string.IsNullOrEmpty(connectionId))
                return null;
            object manager = Core.Instance.Connections;
            if (manager == null)
                return null;
            IEnumerable direct = manager as IEnumerable;
            if (direct != null)
            {
                Connection found = Match(direct, connectionId);
                if (found != null)
                    return found;
            }
            foreach (PropertyInfo p in manager.GetType().GetProperties(BindingFlags.Public | BindingFlags.Instance))
            {
                if (p.GetIndexParameters().Length != 0 || !typeof(IEnumerable).IsAssignableFrom(p.PropertyType) || p.PropertyType == typeof(string))
                    continue;
                IEnumerable items;
                try
                {
                    items = p.GetValue(manager, null) as IEnumerable;
                }
                catch (Exception)
                {
                    continue;
                }
                Connection found = items != null ? Match(items, connectionId) : null;
                if (found != null)
                    return found;
            }
            return null;
        }

        private static Connection Match(IEnumerable items, string connectionId)
        {
            foreach (object item in items)
            {
                Connection c = item as Connection;
                if (c != null && c.Id == connectionId)
                    return c;
            }
            return null;
        }

        private static double MeasureClockResolutionMicroseconds()
        {
            long smallest = long.MaxValue;
            long previous = DateTime.UtcNow.Ticks;
            Stopwatch guard = Stopwatch.StartNew();
            int changes = 0;
            while (changes < 20 && guard.ElapsedMilliseconds < 200)
            {
                long now = DateTime.UtcNow.Ticks;
                if (now != previous)
                {
                    smallest = Math.Min(smallest, now - previous);
                    previous = now;
                    changes++;
                }
            }
            return smallest == long.MaxValue ? double.NaN : smallest / 10.0;
        }

        private static string SafeString(object value)
        {
            return value == null ? null : value.ToString();
        }
    }

    // Ecriture JSON minimale, sans dependance : nombres en culture invariante (aller-retour exact),
    // NaN et infinis -> null, chaines echappees. Les heures sont des "ticks" .NET (100 ns depuis
    // 0001-01-01) accompagnes de leur nature : U = UTC, L = locale convertie en UTC,
    // N = non specifiee (transmise telle quelle ; FLUXES verifie sa coherence).
    internal sealed class JsonLine
    {
        private readonly StringBuilder sb = new StringBuilder(256);
        private bool first = true;

        public JsonLine()
        {
            this.sb.Append('{');
        }

        private void Key(string key)
        {
            if (!this.first)
                this.sb.Append(',');
            this.first = false;
            this.sb.Append('"').Append(key).Append("\":");
        }

        public void Str(string key, string value)
        {
            this.Key(key);
            this.AppendString(value);
        }

        public void Num(string key, double value)
        {
            this.Key(key);
            this.AppendNumber(value);
        }

        public void Int(string key, long value)
        {
            this.Key(key);
            this.sb.Append(value.ToString(CultureInfo.InvariantCulture));
        }

        public void Bool(string key, bool value)
        {
            this.Key(key);
            this.sb.Append(value ? "true" : "false");
        }

        public void Null(string key)
        {
            this.Key(key);
            this.sb.Append("null");
        }

        public void Ticks(string key, DateTime value)
        {
            string kind;
            long ticks;
            if (value.Kind == DateTimeKind.Utc)
            {
                kind = "U";
                ticks = value.Ticks;
            }
            else if (value.Kind == DateTimeKind.Local)
            {
                kind = "L";
                ticks = value.ToUniversalTime().Ticks;
            }
            else
            {
                kind = "N";
                ticks = value.Ticks;
            }
            this.Int(key, ticks);
            this.Str(key == "ts" ? "tk" : key + "_kind", kind);
        }

        // Valeur de type non garanti par la documentation (int, long, double, nullable...).
        public void Any(string key, object value)
        {
            this.Key(key);
            this.AppendAny(value);
        }

        private void AppendAny(object value)
        {
            if (value == null)
                this.sb.Append("null");
            else if (value is bool)
                this.sb.Append((bool)value ? "true" : "false");
            else if (value is DateTime)
                this.AppendString(((DateTime)value).ToString("o", CultureInfo.InvariantCulture));
            else if (value is TimeSpan)
                this.AppendNumber(((TimeSpan)value).TotalMilliseconds);
            else if (value is string || value is Enum)
                this.AppendString(value.ToString());
            else if (value is IConvertible)
                this.AppendNumber(Convert.ToDouble(value, CultureInfo.InvariantCulture));
            else
                this.AppendString(value.ToString());
        }

        public void Level2Quotes(string key, IEnumerable<Level2Quote> quotes)
        {
            this.Key(key);
            if (quotes == null)
            {
                this.sb.Append("null");
                return;
            }
            this.sb.Append('[');
            bool firstItem = true;
            foreach (Level2Quote q in quotes)
            {
                if (q == null)
                    continue;
                if (!firstItem)
                    this.sb.Append(',');
                firstItem = false;
                this.sb.Append('[');
                this.AppendNumber(q.Price);
                this.sb.Append(',');
                this.AppendNumber(q.Size);
                this.sb.Append(',');
                this.AppendAny(q.NumberOrders);
                this.sb.Append(',');
                this.AppendString(q.Id);
                this.sb.Append(',');
                this.sb.Append(q.Closed ? "true" : "false");
                this.sb.Append(']');
            }
            this.sb.Append(']');
        }

        public void Level2Items(string key, IEnumerable<Level2Item> items)
        {
            this.Key(key);
            if (items == null)
            {
                this.sb.Append("null");
                return;
            }
            this.sb.Append('[');
            bool firstItem = true;
            foreach (Level2Item item in items)
            {
                if (item == null)
                    continue;
                if (!firstItem)
                    this.sb.Append(',');
                firstItem = false;
                DateTime t = item.QuoteTime;
                long ticks = t.Kind == DateTimeKind.Local ? t.ToUniversalTime().Ticks : t.Ticks;
                string kind = t.Kind == DateTimeKind.Utc ? "U" : t.Kind == DateTimeKind.Local ? "L" : "N";
                this.sb.Append('[');
                this.AppendNumber(item.Price);
                this.sb.Append(',');
                this.AppendNumber(item.Size);
                this.sb.Append(',');
                this.AppendAny(item.NumberOrders);
                this.sb.Append(',');
                this.sb.Append(ticks.ToString(CultureInfo.InvariantCulture));
                this.sb.Append(",\"").Append(kind).Append("\"]");
            }
            this.sb.Append(']');
        }

        public string Finish(long seq)
        {
            this.Int("seq", seq);
            this.sb.Append('}');
            return this.sb.ToString();
        }

        public string Close()
        {
            this.sb.Append('}');
            return this.sb.ToString();
        }

        private void AppendNumber(double value)
        {
            if (double.IsNaN(value) || double.IsInfinity(value))
                this.sb.Append("null");
            else
                this.sb.Append(value.ToString("R", CultureInfo.InvariantCulture));
        }

        private void AppendString(string value)
        {
            if (value == null)
            {
                this.sb.Append("null");
                return;
            }
            this.sb.Append('"');
            foreach (char ch in value)
            {
                switch (ch)
                {
                    case '"':
                        this.sb.Append("\\\"");
                        break;
                    case '\\':
                        this.sb.Append("\\\\");
                        break;
                    case '\n':
                        this.sb.Append("\\n");
                        break;
                    case '\r':
                        this.sb.Append("\\r");
                        break;
                    case '\t':
                        this.sb.Append("\\t");
                        break;
                    default:
                        if (ch < ' ' || ch == '\u2028' || ch == '\u2029')
                            this.sb.Append("\\u").Append(((int)ch).ToString("x4", CultureInfo.InvariantCulture));
                        else
                            this.sb.Append(ch);
                        break;
                }
            }
            this.sb.Append('"');
        }
    }
}
