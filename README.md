# Bern Events ICS Generator

A Python application that scrapes events from multiple sources in Bern, Switzerland, and generates a combined ICS calendar file.

## Features

- **Multi-source event collection**: Fetches events from DracheNäscht, Jassverzeichnis, and BÄRN SPIUT!
- **Modular architecture**: Clean separation of concerns with dedicated scrapers and utilities
- **Error handling**: Robust error handling with fallback mechanisms
- **Logging**: Comprehensive logging for debugging and monitoring
- **ICS generation**: Creates properly formatted ICS files with event details

## Project Structure

```
calendar/
├── src/
│   ├── __init__.py
│   ├── event_manager.py          # Main coordinator for all scrapers
│   ├── scrapers/
│   │   ├── __init__.py
│   │   ├── drachenaescht_scraper.py  # DracheNäscht events scraper
│   │   ├── jass_scraper.py           # Jass events scraper
│   │   └── baern_spiut_scraper.py    # BÄRN SPIUT! events scraper
│   └── utils/
│       ├── __init__.py
│       └── ics_generator.py      # ICS file generation utilities
├── main.py                       # Main execution script
├── requirements.txt              # Python dependencies
└── README.md                     # This file
```

## Installation

1. Clone or download this repository
2. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```

## Usage

### Basic Usage

Run the main script to generate a combined ICS file:

```bash
python main.py
```

This will:
1. Fetch events from all sources
2. Display a summary of collected events
3. Generate `all_bern_events.ics` file

### Output

The script generates an ICS file containing:
- **DracheNäscht events**: Magic tournaments, Dragon's Guild, Spielnacht, etc.
- **Jass events**: Jass tournaments and events near Bern
- **BÄRN SPIUT!**: Annual board game event in Bern

Each event includes:
- Title and description
- Date and time
- Location
- Source URL
- Contact information

## Event Sources

### DracheNäscht (https://fatamorgana.ch/anlaesse)
- Magic: The Gathering tournaments
- Dragon's Guild role-playing events
- Spielnacht (game nights)
- Star Wars Unlimited events
- Tichu tournaments

### Jassverzeichnis (https://jassverzeichnis.ch)
- Jass tournaments near Bern
- Different Jass variants (Schieber, Differenzler, Coiffeur)
- Distance information from Bern

### BÄRN SPIUT! (https://www.spielpraxis.ch/b%C3%A4rn-spiut)
- Annual board game event
- Family-friendly activities
- Food and drinks
- Prototype testing

## Configuration

### Logging

The application uses Python's logging module. You can adjust the log level by modifying the logging configuration in `main.py`:

```python
logging.basicConfig(level=logging.DEBUG)  # For more detailed logs
```

### Customization

To add new event sources:

1. Create a new scraper in `src/scrapers/`
2. Inherit from a base scraper pattern
3. Add the scraper to `EventManager` in `src/event_manager.py`

## Error Handling

The application includes robust error handling:

- **Network errors**: Graceful fallback to sample events
- **Parsing errors**: Individual event failures don't stop the entire process
- **File I/O errors**: Proper error messages and cleanup

## Dependencies

- `requests`: HTTP requests for web scraping
- `beautifulsoup4`: HTML parsing
- `icalendar`: ICS file generation
- `pytz`: Timezone handling

## Troubleshooting

### Common Issues

1. **No events found**: Check internet connection and website availability
2. **Import errors**: Ensure all dependencies are installed
3. **Permission errors**: Check file write permissions in the current directory

### Debug Mode

For detailed debugging, run with debug logging:

```python
# In main.py, change logging level to:
logging.basicConfig(level=logging.DEBUG)
```

## Contributing

To contribute to this project:

1. Follow the existing code structure
2. Add proper error handling and logging
3. Include type hints for all functions
4. Test with different event sources

## License

This project is open source. Feel free to modify and distribute.

## Support

For issues or questions, please check the logging output for detailed error information. 
## Subscribable feeds (automatic, for Proton Calendar etc.)

`feeds/` builds **subscribable** ICS feeds and GitHub Actions keeps them up to date.

- Config: `feeds/config.yaml` — one entry per feed, each with one or more sources
- Output: `docs/<feed-id>.ics` and `docs/all.ics` (all feeds merged)
- Schedule: `.github/workflows/feeds.yml` — every Monday, plus manual run ("Run workflow")
- Feed URLs (GitHub Pages, source = branch `main`, folder `/docs`):
  `https://andygubser.github.io/ics-generator/<feed-id>.ics`, e.g. `all.ics` (everything)

| Feed id | Content | Source |
|---|---|---|
| `spielnacht` | Spielnacht im DracheNäscht | fatamorgana.ch event page |
| `glp-schweiz` | GLP Schweiz agenda (without lab events and board meetings) | glp.swiss (Eventin) |
| `glp-kanton-bern` | GLP Kanton Bern | be.glp.swiss, categories kanton-bern / event-kanton-bern |
| `glp-stadt-bern` | GLP Stadt Bern | be.glp.swiss, category wahlkreis-stadt-bern |
| `glp-lab` | glp lab (CinCin, MV, Ideenküche …) | glplab.ch/veranstaltungen + glp.swiss category glp-lab |
| `jglp` | Junge Grünliberale | be.glp.swiss, titles containing "jglp" |
| `moral-ambition` | Moral Ambition events in Switzerland | Eventfrog search "moral ambition" |
| `venalu` | VENALU – Verein Nachhaltigkeit Luzern | venalu.ch (Wix Events) |

Behaviour: past events are kept, events that disappear from a page are removed,
and if a source fails, its previous events are kept and the workflow run fails (GitHub emails you).

Run locally:

```bash
pip install -r requirements.txt
python -m feeds.build
```

### Adding a source

1. Same page type (a fatamorgana.ch event page): just add another entry in `feeds/config.yaml`
   (`type: fatamorgana_event`, `url: ...`).
2. Generic source types:
   - `eventin`: WordPress sites with the Eventin plugin (all `*.glp.swiss` sites);
     filter with `categories`, `exclude_categories`, `title_include`, `title_exclude`
   - `jsonld_links`: a listing page linking to pages with schema.org Event data
     (Eventfrog searches/organizer pages, Wix Events sites); `link_pattern`, `include`
   - `glplab`: glplab.ch events page
   Add `allow_empty: true` where "no events right now" is normal.
3. New site: add `feeds/sources/<site>.py` with `fetch(cfg, tz) -> list[Event]`
   and register it in `feeds/sources/__init__.py` under a new `type`.
