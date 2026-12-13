// Lit le texte d'images avec la reconnaissance de texte de Windows.
// Entrée (stdin, binaire) : largeur, hauteur (int32), puis les pixels BGRA. Sortie (stdout) : int32 taille + UTF-8.
// Une ligne par ligne de texte ; chaque mot : x,y,l,h<TAB>mot, mots séparés par U+001F.
using System;
using System.IO;
using System.Text;
using System.Threading;
using Windows.Foundation;
using Windows.Storage.Streams;
using Windows.Graphics.Imaging;
using Windows.Media.Ocr;

static class Programme
{
    static void Remplir(Stream s, byte[] b, int n)
    {
        int lu = 0;
        while (lu < n) { int k = s.Read(b, lu, n - lu); if (k <= 0) throw new EndOfStreamException(); lu += k; }
    }

    static IBuffer Tampon(byte[] b) { using (var d = new DataWriter()) { d.WriteBytes(b); return d.DetachBuffer(); } }

    static OcrResult Attendre(IAsyncOperation<OcrResult> op)
    {
        var fini = new ManualResetEvent(false);
        op.Completed = (o, etat) => fini.Set();
        fini.WaitOne();
        return op.GetResults();
    }

    static int Main()
    {
        var entree = Console.OpenStandardInput(1 << 20);
        var sortie = Console.OpenStandardOutput();
        var lecteur = OcrEngine.TryCreateFromUserProfileLanguages();
        if (lecteur == null) { Console.Error.WriteLine("Aucune langue de lecture installee"); return 2; }
        var tete = new byte[8];
        while (true)
        {
            int k = entree.Read(tete, 0, 1);
            if (k <= 0) return 0;
            var reste = new byte[7]; Remplir(entree, reste, 7); Array.Copy(reste, 0, tete, 1, 7);
            int l = BitConverter.ToInt32(tete, 0), h = BitConverter.ToInt32(tete, 4);
            var pixels = new byte[l * h * 4]; Remplir(entree, pixels, pixels.Length);
            var sb = new StringBuilder();
            using (var image = SoftwareBitmap.CreateCopyFromBuffer(Tampon(pixels), BitmapPixelFormat.Bgra8, l, h, BitmapAlphaMode.Ignore))
            {
                var r = Attendre(lecteur.RecognizeAsync(image));
                foreach (var ligne in r.Lines)
                {
                    bool premier = true;
                    foreach (var mot in ligne.Words)
                    {
                        if (!premier) sb.Append('\u001f');
                        premier = false;
                        var b = mot.BoundingRect;
                        sb.Append((int)b.X).Append(',').Append((int)b.Y).Append(',').Append((int)b.Width).Append(',').Append((int)b.Height).Append('\t').Append(mot.Text);
                    }
                    sb.Append('\n');
                }
            }
            var octets = Encoding.UTF8.GetBytes(sb.ToString());
            sortie.Write(BitConverter.GetBytes(octets.Length), 0, 4);
            sortie.Write(octets, 0, octets.Length);
            sortie.Flush();
        }
    }
}
