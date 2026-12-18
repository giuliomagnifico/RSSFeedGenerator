### Feed RSS

I Feed RSS generati sono disponibili su:

https://giuliomagnifico.github.io/RSSFeedGenerator/

Reddit r/italy (nuovi post): https://giuliomagnifico.github.io/RSSFeedGenerator/reddit-italy.xml

Il generatore Reddit legge i post pubblici dall'HTML di /r/italy/new senza usare le API JSON. Se Reddit blocca la richiesta o il parser non trova post validi, il feed XML precedente viene conservato. L'accesso dai runner GitHub Actions non è garantito.

Reuters Technology: https://giuliomagnifico.github.io/RSSFeedGenerator/reuters-technology.xml

AP News Technology: https://giuliomagnifico.github.io/RSSFeedGenerator/apnews-technology.xml

I due generatori leggono direttamente l'HTML delle pagine [Reuters Technology](https://www.reuters.com/technology/) e [AP News Technology](https://apnews.com/technology), senza intermediari. Generano solo titoli e link originali, più date quando presenti nella pagina, fino a 100 articoli. Conservano l'ultimo XML valido in caso di errori o blocchi. Non aggirano le protezioni dei siti e non effettuano nuovi tentativi in caso di errori HTTP. Le condizioni d'uso richiedono autorizzazione per l'accesso automatizzato; verificare di averla prima di attivare la generazione. Gli XML saranno disponibili dopo la prima generazione riuscita.

### License

GNU General Public License version 2.0 (GPLv2)

### Credits

* [Andrea Draghetti](https://github.com/drego85) is the original creator of the project

* [Giulio Magnifico](https://github.com/giuliomagnifico) maintains this fork and additional feed generators

Special thanks:

* [Padraic Cunningham](http://stackexchange.com/users/2456564/padraic-cunningham?tab=accounts) to support for coding.
