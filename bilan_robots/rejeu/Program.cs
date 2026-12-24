using System; using System.Collections.Generic; using System.Globalization; using System.IO; using System.Linq;
#if W1
using W1NQ; using Moteur = W1NQ.MoteurW1; using Rejeu = W1NQ.RejeuW1;
#else
using XGBoostNQ; using Moteur = XGBoostNQ.MoteurXGB; using Rejeu = XGBoostNQ.RejeuXGB;
#endif
// Rejoue W1 ou XGBoost avec son propre moteur sur toutes les seances et ecrit ses trades, sans limite du jour.
// Usage : rejeu <minutes.csv.gz> <trades.csv>
class Program {
  static int Main(string[] a) {
    var inv = CultureInfo.InvariantCulture; var ici = typeof(Moteur).Assembly;
    var modele = Arbres.Lire(ici.GetManifestResourceStream(ici.GetManifestResourceNames().Single()));
    var bot = new Moteur(modele); var jours = Rejeu.LireJours(Rejeu.Lignes(a[0]), DateTime.MaxValue);
    Rejeu.Jouer(bot, jours);
    var l = new List<string> { "jour,sens,m_in,m_out,entree,sortie" };
    l.AddRange(bot.Trades.Select(t => $"{t.Jour:yyyy-MM-dd},{t.Sens},{t.MinuteEntree},{t.MinuteSortie},{t.Entree.ToString("R", inv)},{t.Sortie.ToString("R", inv)}"));
    File.WriteAllLines(a[1], l);
    Console.WriteLine($"{jours.Count} seances, {bot.Trades.Count} trades ; modele entraine jusqu'au {modele.EntraineJusqua}");
    return 0;
  }
}
