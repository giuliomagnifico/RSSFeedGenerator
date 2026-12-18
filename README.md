### Feed RSS

I Feed RSS generati sono disponibili su:

https://giuliomagnifico.github.io/RSSFeedGenerator/

Reddit r/italy (nuovi post): https://giuliomagnifico.github.io/RSSFeedGenerator/reddit-italy.xml

Il generatore Reddit legge i post pubblici dall'HTML di /r/italy/new senza usare le API JSON. Se Reddit blocca la richiesta o il parser non trova post validi, il feed XML precedente viene conservato. L'accesso dai runner GitHub Actions non è garantito.

Reuters Technology: https://giuliomagnifico.github.io/RSSFeedGenerator/reuters-technology.xml

AP News Technology: https://giuliomagnifico.github.io/RSSFeedGenerator/apnews-technology.xml

I due feed tecnologici usano fonti RSS pubbliche: [Google News (Reuters Technology)](https://news.google.com/rss/search?q=when%3A7d+site%3Areuters.com%2Ftechnology&hl=en-US&gl=US&ceid=US%3Aen) e [Associated Press su Flipboard](https://flipboard.com/@associatedpress/technology-uvt65hdqz.rss). Non effettuano scraping diretto delle testate. Contengono solo titoli, link e date, fino a 100 articoli, con deduplicazione e conservazione dell'ultimo XML in caso di errori. I link Reuters possono passare da Google News. Le fonti possono non includere tutti gli articoli delle pagine originali; gli XML saranno disponibili dopo la prima generazione riuscita.

### License

GNU General Public License version 2.0 (GPLv2)

### Credits

* [Andrea Draghetti](https://github.com/drego85) is the original creator of the project

* [Giulio Magnifico](https://github.com/giuliomagnifico) maintains this fork and additional feed generators

Special thanks:

* [Padraic Cunningham](http://stackexchange.com/users/2456564/padraic-cunningham?tab=accounts) to support for coding.
