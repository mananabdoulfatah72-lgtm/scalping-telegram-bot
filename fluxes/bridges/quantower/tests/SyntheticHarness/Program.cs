// Banc d'essai SYNTHETIC_TEST de la passerelle FLUXES (voir SyntheticHarness.csproj).
//
// Usage : SyntheticHarness --port 47011 --seconds 5 [--rate 2000] [--levels 10]
//                          [--conn-drop-at 2] [--abrupt] [--no-time]
//   --conn-drop-at S : a S secondes, la "connexion" synthetique passe Disconnected puis Connected
//   --abrupt         : fin sans Stop (pas de message "bye"), comme un arret brutal de Quantower
// Toutes les donnees sont SYNTHETIQUES (marche aleatoire deterministe), jamais du marche reel.

using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Globalization;
using System.Threading;
using FluxesDataBridge;
using TradingPlatform.BusinessLayer;
using TradingPlatform.BusinessLayer.Integration;

internal static class Program
{
    private const double Tick = 0.25;

    private static int Main(string[] args)
    {
        int port = 47011;
        double seconds = 5;
        int rate = 2000;
        int levels = 10;
        double connDropAt = -1;
        bool abrupt = false;
        for (int i = 0; i < args.Length; i++)
        {
            switch (args[i])
            {
                case "--port": port = int.Parse(args[++i], CultureInfo.InvariantCulture); break;
                case "--seconds": seconds = double.Parse(args[++i], CultureInfo.InvariantCulture); break;
                case "--rate": rate = int.Parse(args[++i], CultureInfo.InvariantCulture); break;
                case "--levels": levels = int.Parse(args[++i], CultureInfo.InvariantCulture); break;
                case "--conn-drop-at": connDropAt = double.Parse(args[++i], CultureInfo.InvariantCulture); break;
                case "--abrupt": abrupt = true; break;
                default:
                    Console.Error.WriteLine("argument inconnu : " + args[i]);
                    return 2;
            }
        }

        Connection connection = new Connection { Id = "synthetic-connection", Name = "SYNTHETIC", VendorName = "SYNTHETIC_TEST" };
        Core.Instance.Connections.ActiveConnections = new[] { connection };
        Symbol symbol = new Symbol
        {
            Id = "ESZ6-SYNTHETIC",
            Name = "ESZ6",
            Root = "ES",
            Description = "SYNTHETIC TEST DATA - NOT MARKET DATA",
            ConnectionId = connection.Id,
            Exchange = "SYNTHETIC",
            ExpirationDate = new DateTime(2026, 12, 18, 0, 0, 0, DateTimeKind.Utc),
            TickSize = Tick,
        };

        SyntheticBook book = new SyntheticBook(6000.00, levels + 5);
        symbol.DepthOfMarket.TestProvider = p => book.Aggregate(p.LevelsCount);

        FluxesDataBridgeStrategy strategy = new FluxesDataBridgeStrategy { CurrentSymbol = symbol, Port = port, LevelsRequested = levels, SnapshotIntervalMs = 100 };
        strategy.TestLog += (level, message) => Console.Error.WriteLine("[" + level + "] " + message);
        strategy.Run();

        Random random = new Random(20261204);
        Stopwatch watch = Stopwatch.StartNew();
        long tradeId = 0;
        bool dropped = false;
        double periodMs = 1000.0 / Math.Max(1, rate);
        long emitted = 0;
        while (watch.Elapsed.TotalSeconds < seconds)
        {
            if (connDropAt >= 0 && !dropped && watch.Elapsed.TotalSeconds >= connDropAt)
            {
                dropped = true;
                connection.TestSetState(ConnectionState.Disconnected);
                Thread.Sleep(300);
                connection.TestSetState(ConnectionState.Connected);
            }

            DateTime now = DateTime.UtcNow;
            int kind = random.Next(10);
            if (kind < 2)
            {
                bool buy = random.Next(2) == 0;
                symbol.TestRaiseLast(new Last
                {
                    Price = buy ? book.BestAsk : book.BestBid,
                    Size = 1 + random.Next(5),
                    AggressorFlag = buy ? AggressorFlag.Buy : AggressorFlag.Sell,
                    TradeId = (++tradeId).ToString(CultureInfo.InvariantCulture),
                    TickDirection = TickDirection.Undefined,
                    Time = now,
                });
            }
            else if (kind < 4)
            {
                symbol.TestRaiseQuote(new Quote { Bid = book.BestBid, BidSize = book.SizeAt(true, 0), Ask = book.BestAsk, AskSize = book.SizeAt(false, 0), Time = now });
            }
            else
            {
                foreach (Level2Quote q in book.RandomChange(random, now))
                    symbol.TestRaiseLevel2(q, null);
            }
            emitted++;
            double targetMs = emitted * periodMs;
            while (watch.Elapsed.TotalMilliseconds < targetMs)
                Thread.SpinWait(50);
        }

        Thread.Sleep(1500); // au moins un battement de coeur apres le dernier evenement
        if (abrupt)
        {
            Console.Error.WriteLine("arret brutal simule (pas de Stop)");
            Console.Out.Flush();
            Environment.Exit(0);
        }
        strategy.Stop();
        foreach (StrategyMetric metric in strategy.GetMetrics())
            Console.WriteLine(metric.Name + " = " + metric.FormattedValue);
        return 0;
    }
}

// Carnet synthetique de N niveaux par cote, prix sur la grille de 0.25 (meilleur bid = mid).
internal sealed class SyntheticBook
{
    private const double Tick = 0.25;
    private readonly int depth;
    private readonly SortedDictionary<double, double> bids = new SortedDictionary<double, double>();
    private readonly SortedDictionary<double, double> asks = new SortedDictionary<double, double>();
    private readonly object gate = new object();
    private double mid;

    public SyntheticBook(double mid, int depth)
    {
        this.mid = mid;
        this.depth = depth;
        this.Rebuild();
    }

    public double BestBid
    {
        get
        {
            lock (this.gate)
                return this.mid;
        }
    }

    public double BestAsk
    {
        get
        {
            lock (this.gate)
                return this.mid + Tick;
        }
    }

    public double SizeAt(bool bid, int level)
    {
        lock (this.gate)
        {
            double price = bid ? this.mid - level * Tick : this.mid + Tick + level * Tick;
            SortedDictionary<double, double> side = bid ? this.bids : this.asks;
            return side.TryGetValue(price, out double size) ? size : 0;
        }
    }

    private void Rebuild()
    {
        this.bids.Clear();
        this.asks.Clear();
        for (int i = 0; i < this.depth; i++)
        {
            this.bids[this.mid - i * Tick] = 10 + i;
            this.asks[this.mid + Tick + i * Tick] = 10 + i;
        }
    }

    public IEnumerable<Level2Quote> RandomChange(Random random, DateTime now)
    {
        List<Level2Quote> changes = new List<Level2Quote>();
        lock (this.gate)
        {
            if (random.Next(50) == 0)
            {
                // Le prix se deplace d'un tick : un niveau disparait d'un cote, un autre apparait.
                double step = random.Next(2) == 0 ? Tick : -Tick;
                Dictionary<double, double> oldBids = new Dictionary<double, double>(this.bids);
                Dictionary<double, double> oldAsks = new Dictionary<double, double>(this.asks);
                this.mid += step;
                this.Rebuild();
                foreach (KeyValuePair<double, double> kv in oldBids)
                    if (!this.bids.ContainsKey(kv.Key))
                        changes.Add(Make(QuotePriceType.Bid, kv.Key, 0, true, now));
                foreach (KeyValuePair<double, double> kv in oldAsks)
                    if (!this.asks.ContainsKey(kv.Key))
                        changes.Add(Make(QuotePriceType.Ask, kv.Key, 0, true, now));
                foreach (KeyValuePair<double, double> kv in this.bids)
                    if (!oldBids.ContainsKey(kv.Key))
                        changes.Add(Make(QuotePriceType.Bid, kv.Key, kv.Value, false, now));
                foreach (KeyValuePair<double, double> kv in this.asks)
                    if (!oldAsks.ContainsKey(kv.Key))
                        changes.Add(Make(QuotePriceType.Ask, kv.Key, kv.Value, false, now));
                return changes;
            }
            bool bid = random.Next(2) == 0;
            int level = random.Next(this.depth);
            double price = bid ? this.mid - level * Tick : this.mid + Tick + level * Tick;
            double size = 1 + random.Next(200);
            (bid ? this.bids : this.asks)[price] = size;
            changes.Add(Make(bid ? QuotePriceType.Bid : QuotePriceType.Ask, price, size, false, now));
        }
        return changes;
    }

    private static Level2Quote Make(QuotePriceType side, double price, double size, bool closed, DateTime now)
    {
        return new Level2Quote
        {
            PriceType = side,
            Price = price,
            Size = size,
            Closed = closed,
            Id = (side == QuotePriceType.Bid ? "B" : "A") + price.ToString("R", CultureInfo.InvariantCulture),
            NumberOrders = 1 + (int)(size / 10),
            Priority = 0,
            ImpliedSize = double.NaN,
            Time = now,
        };
    }

    public DepthOfMarketAggregatedCollections Aggregate(int levelsCount)
    {
        lock (this.gate)
        {
            DateTime now = DateTime.UtcNow;
            List<Level2Item> b = new List<Level2Item>();
            List<Level2Item> a = new List<Level2Item>();
            foreach (KeyValuePair<double, double> kv in this.bids)
                b.Insert(0, new Level2Item { Price = kv.Key, Size = kv.Value, NumberOrders = 1 + (int)(kv.Value / 10), QuoteTime = now });
            foreach (KeyValuePair<double, double> kv in this.asks)
                a.Add(new Level2Item { Price = kv.Key, Size = kv.Value, NumberOrders = 1 + (int)(kv.Value / 10), QuoteTime = now });
            if (b.Count > levelsCount)
                b.RemoveRange(levelsCount, b.Count - levelsCount);
            if (a.Count > levelsCount)
                a.RemoveRange(levelsCount, a.Count - levelsCount);
            return new DepthOfMarketAggregatedCollections { Bids = b.ToArray(), Asks = a.ToArray() };
        }
    }
}
