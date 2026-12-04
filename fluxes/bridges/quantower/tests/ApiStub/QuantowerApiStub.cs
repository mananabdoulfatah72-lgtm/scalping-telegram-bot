// COPIE DE TEST - CE N'EST PAS QUANTOWER.
//
// Ce fichier reproduit UNIQUEMENT les membres de l'API Quantower utilises par la passerelle
// FLUXES, avec les signatures relevees dans la documentation officielle (api.quantower.com,
// help.quantower.com) et dans les exemples officiels (github.com/Quantower/Examples).
// Il sert a deux choses, hors de Quantower :
//   1. verifier que la passerelle compile contre ces signatures ;
//   2. la faire tourner avec des donnees SYNTHETIC_TEST pour tester le protocole de bout en bout.
// Il n'est jamais copie dans Quantower et ne prouve rien sur le flux reel : seule la recette
// live sur votre PC (fluxes quantower recette) le fait.
//
// Hypotheses non verifiees dans la documentation, signalees ici :
//   * MessageQuote.Time (DateTime) : la passerelle la lit par reflexion et transmet null si
//     elle n'existe pas sous ce nom ;
//   * la forme de ConnectionsManager : la passerelle cherche la connexion par reflexion ;
//     cette copie utilise volontairement un nom de propriete arbitraire ("ActiveConnections").

using System;
using System.Collections.Generic;
using TradingPlatform.BusinessLayer.Integration;

namespace TradingPlatform.BusinessLayer.Integration
{
    public enum QuotePriceType
    {
        Bid,
        Ask,
    }
}

namespace TradingPlatform.BusinessLayer
{
    public enum StrategyLoggingLevel
    {
        Info,
        Error,
        Trading,
    }

    public enum BusinessObjectState
    {
        Fake,
        Real,
    }

    public enum ConnectionState
    {
        Connected,
        Disconnected,
        Connecting,
    }

    public enum AggressorFlag
    {
        NotSet,
        Buy,
        Sell,
    }

    public enum TickDirection
    {
        Undefined,
        Up,
        Down,
    }

    public enum AggregateMethod
    {
        ByMMIDAndPrice,
        ByPriceLVL,
        None,
    }

    [AttributeUsage(AttributeTargets.Property | AttributeTargets.Field)]
    public sealed class InputParameterAttribute : Attribute
    {
        public InputParameterAttribute(string name = "", int sortIndex = 0, double minimum = int.MinValue,
            double maximum = int.MaxValue, double increment = 0.01, int decimalPlaces = 2, object[] variants = null)
        {
            this.Name = name;
            this.SortIndex = sortIndex;
        }

        public string Name { get; }

        public int SortIndex { get; }
    }

    public sealed class StrategyMetric
    {
        public string Name { get; set; }

        public string FormattedValue { get; set; }
    }

    public interface ICurrentSymbol
    {
        Symbol CurrentSymbol { get; set; }
    }

    public abstract class Strategy
    {
        protected Strategy()
        {
        }

        public string Name { get; set; }

        public string Description { get; set; }

        public virtual string[] MonitoringConnectionsIds => Array.Empty<string>();

        // Copie de test uniquement : permet au banc d'essai de lire les journaux.
        public event Action<StrategyLoggingLevel, string> TestLog;

        public void Run() => this.OnRun();

        public void Stop() => this.OnStop();

        public void Remove() => this.OnRemove();

        public List<StrategyMetric> GetMetrics() => this.OnGetMetrics();

        protected virtual void OnCreated()
        {
        }

        protected virtual void OnRun()
        {
        }

        protected virtual void OnStop()
        {
        }

        protected virtual void OnRemove()
        {
        }

        protected virtual List<StrategyMetric> OnGetMetrics() => new List<StrategyMetric>();

        protected void Log(string message, StrategyLoggingLevel level = StrategyLoggingLevel.Info)
        {
            this.TestLog?.Invoke(level, message);
        }
    }

    public class BusinessObjectInfo
    {
    }

    public abstract class MessageQuote
    {
        public DateTime Time { get; set; }
    }

    public class Last : MessageQuote
    {
        public double Price { get; set; }

        public double Size { get; set; }

        public AggressorFlag AggressorFlag { get; set; }

        public string TradeId { get; set; }

        public TickDirection TickDirection { get; set; }
    }

    public class Quote : MessageQuote
    {
        public double Bid { get; set; }

        public double BidSize { get; set; }

        public double Ask { get; set; }

        public double AskSize { get; set; }
    }

    public class Level2Quote : MessageQuote
    {
        public QuotePriceType PriceType { get; set; }

        public double Price { get; set; }

        public double Size { get; set; }

        public bool Closed { get; set; }

        public string Id { get; set; }

        public int NumberOrders { get; set; }

        public long Priority { get; set; }

        public double ImpliedSize { get; set; }
    }

    public class DOMQuote : MessageQuote
    {
        public List<Level2Quote> Bids { get; set; } = new List<Level2Quote>();

        public List<Level2Quote> Asks { get; set; } = new List<Level2Quote>();
    }

    public class Level2Item
    {
        public double Price { get; set; }

        public double Size { get; set; }

        public int NumberOrders { get; set; }

        public DateTime QuoteTime { get; set; }
    }

    public class GetLevel2ItemsParameters
    {
        public AggregateMethod AggregateMethod { get; set; }

        public int LevelsCount { get; set; }

        public bool CalculateCumulative { get; set; }

        public double CustomTickSize { get; set; }
    }

    public class DepthOfMarketAggregatedCollections
    {
        public Level2Item[] Asks { get; set; } = Array.Empty<Level2Item>();

        public Level2Item[] Bids { get; set; } = Array.Empty<Level2Item>();
    }

    public class DepthOfMarket
    {
        // Copie de test uniquement : le banc d'essai fournit le carnet.
        public Func<GetLevel2ItemsParameters, DepthOfMarketAggregatedCollections> TestProvider { get; set; }

        public DepthOfMarketAggregatedCollections GetDepthOfMarketAggregatedCollections(GetLevel2ItemsParameters parameters = null)
            => this.TestProvider != null ? this.TestProvider(parameters) : new DepthOfMarketAggregatedCollections();
    }

    public delegate void LastHandler(Symbol symbol, Last last);

    public delegate void QuoteHandler(Symbol symbol, Quote quote);

    public delegate void Level2Handler(Symbol symbol, Level2Quote level2, DOMQuote dom);

    public class Symbol
    {
        public string Id { get; set; }

        public string Name { get; set; }

        public string Root { get; set; }

        public string Description { get; set; }

        public string ConnectionId { get; set; }

        public object Exchange { get; set; }

        public DateTime ExpirationDate { get; set; }

        public double TickSize { get; set; }

        public BusinessObjectState State { get; set; } = BusinessObjectState.Real;

        public DepthOfMarket DepthOfMarket { get; } = new DepthOfMarket();

        public event LastHandler NewLast;

        public event QuoteHandler NewQuote;

        public event Level2Handler NewLevel2;

        public BusinessObjectInfo CreateInfo() => new BusinessObjectInfo();

        // Copie de test uniquement : le banc d'essai publie des evenements synthetiques.
        public void TestRaiseLast(Last last) => this.NewLast?.Invoke(this, last);

        public void TestRaiseQuote(Quote quote) => this.NewQuote?.Invoke(this, quote);

        public void TestRaiseLevel2(Level2Quote level2, DOMQuote dom) => this.NewLevel2?.Invoke(this, level2, dom);
    }

    public class ConnectionStateChangedEventArgs : EventArgs
    {
    }

    public sealed class Connection
    {
        public string Id { get; set; }

        public string Name { get; set; }

        public string VendorName { get; set; }

        public ConnectionState State { get; private set; } = ConnectionState.Connected;

        public TimeSpan? PingTime { get; set; }

        public event EventHandler<ConnectionStateChangedEventArgs> StateChanged;

        // Copie de test uniquement.
        public void TestSetState(ConnectionState state)
        {
            this.State = state;
            this.StateChanged?.Invoke(this, new ConnectionStateChangedEventArgs());
        }
    }

    public class ConnectionsManager
    {
        public Connection[] ActiveConnections { get; set; } = Array.Empty<Connection>();
    }

    public class TimeUtils
    {
        public DateTime DateTimeUtcNow => DateTime.UtcNow;
    }

    public class Core
    {
        public static Core Instance { get; } = new Core();

        public ConnectionsManager Connections { get; } = new ConnectionsManager();

        public TimeUtils TimeUtils { get; } = new TimeUtils();

        public Version CurrentVersion { get; } = new Version(0, 0, 0, 0);

        public Symbol GetSymbol(BusinessObjectInfo symbolInfo) => null;
    }
}
