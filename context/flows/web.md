# Flow: web search and page reading

**Summary.** Two core tools behind the `web_search` flag let Ka handle questions about the outside world: `web_search` returns up to five short highlights, each with a title, link and date, and `fetch_page` reads one public page as cleaned text. Providers are tried in order (Exa, Brave, Firecrawl for search; Exa, Firecrawl, then a plain GET for pages), each with its own timeout, and Ka says plainly when all of them fail. Every result is untrusted outside text, so risky tools are blocked for the rest of that turn. The jobs toolkit's `jobs_find_postings` is the same kind of search, so it shares these guards: the personal-query refusal (`server/web/guard.py`), trusted result links and dropping old results (`SEARCH_TOOLS` in `server/agent/context.py`).

```mermaid
flowchart LR
    M[model] -->|web_search query| Q{private chat?}
    Q -->|digits or account names| R[refused]
    Q -->|ok| E[Exa] -->|timeout, 429, 402, 5xx| B[Brave] --> F[Firecrawl]
    E --> W[<=5 results, 400-char snippets, date, link]
    M -->|fetch_page url| C[check_public_url] --> X[Exa contents] --> FS[Firecrawl scrape] --> P[plain GET + clean]
    P --> S[>12,000 chars: small-model summary or cut]
```

## Worked example

"Is the new Villeneuve film on Netflix in Canada?" The model calls `web_search` (`server/toolkits/core/web.py`). Outside a finance chat the query goes straight to `providers.web_search` (`server/web/providers.py`), which tries each configured provider (`providers_from_env` skips any without its key in `.env`: `EXA_API_KEY`, `BRAVE_SEARCH_API_KEY`, `FIRECRAWL_API_KEY`). Exa (`server/web/exa.py`) posts to `/search` with `numResults` and `contents.highlights.maxCharacters: 400`; a timeout (8 s) or an HTTP error falls through to Brave (`/res/v1/web/search`, `X-Subscription-Token`, its `page_age` gives the date) and then Firecrawl (`/v2/search`). Results are cut to five and snippets to 400 characters. A `limit` above five is clamped to five by the argument model rather than rejected: an error cost the model a whole retry round trip for no gain (KA-008). The tool message reaches the model wrapped in `<untrusted source="web_search">` (`wrap_untrusted`, in `server/agent/context.py` so attached files use the same wrapper). If the model wants the page, `fetch_page` first checks the URL is http(s) and resolves to a public address (no loopback, LAN, link-local), then tries Exa `/contents`, Firecrawl `/v2/scrape` and a plain GET (redirects followed by hand, each hop re-checked; only globally routable addresses) whose HTML is stripped of scripts, menus and footers (`server/web/clean.py`). A page over 12,000 characters is summarised by `models.extraction` (falls back to `models.chat`), or just cut when no model can be built. Under `ka serve` in a local model mode the summary follows that mode (`routing.adapter_for`, see [config](config.md#local-model-mode)). On the next owner message, `compact_history` replaces these results with a placeholder in what the model sees.

## Why this way

- **Rules follow the flag.** When `web_search` is off, the tool is absent from the prompt's tool list and its usage rules (`server/toolkits/core/web.md`) are left out, so Ka has nothing to offer; a generic prompt line says to admit a missing tool.
- **Little by default.** Highlights, not pages, keep each call cheap; a full page only on request.
- **Three providers.** Free tiers run out; independent indexes fail differently.
- **Nothing personal leaves in a finance chat, or one with an attached file** (`Db.hides_content`). Queries go to outside companies, so a query or a page URL with four or more digits or an account label or bank name is refused there.
- **Links after outside text.** Once a conversation has read outside text (web, statements, movie data, an attached file), `fetch_page` opens only links the person typed or a web search returned (`known_urls`, `server/agent/context.py`); any other link asks first ("Open ...?"), because a page can tell the model to put data into a link. In a loop no one can say yes, so it is refused, in direct mode too (`PendingWrite.outbound`).
- **Bounded reads.** The plain fetcher streams the page and stops at 2 MB or 20 seconds, and refuses if the address it actually connected to is private (a name that resolves public first and local second cannot reach the LAN). Provider clients are made once per set of keys and reused.
- **Raw results never become memory.** Saving needs `remember` or `propose_memory` (owner approval). `remember` is blocked after untrusted content this turn, and also while outside text from an earlier turn is still in what the model sees: statement text and movie data are not compacted like web results, so a planted line could otherwise steer a save a turn later.

## Failure cases

| Case | Result |
|---|---|
| No key configured | `no web search provider configured (add a key to .env)` |
| All providers fail | `web search unavailable: exa: timeout; brave: HTTP 429; ...` |
| Private or local URL | refused before any request, and again if the connected address is local |
| Unknown link after outside text | approval card "Open <url>?"; declined or in a loop: nothing is fetched |
| Page too big or too slow | cut at 2 MB; `page took too long` after 20 s |
| Personal query in a finance chat | `query looks personal; rephrase it without amounts or account names` |

Source: `server/web/*`, `server/toolkits/core/web.py`, `server/toolkits/jobs/tools.py`, `server/agent/context.py`
