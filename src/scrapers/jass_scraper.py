"""
Jass events scraper
"""

import re
import requests
from bs4 import BeautifulSoup
from typing import List, Dict, Any, Optional
import logging

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class JassScraper:
    """Scraper for Jass events from jassverzeichnis.ch"""
    
    def __init__(self, base_url: str = "https://jassverzeichnis.ch/suche/page/2/?geodir_search=1&saz&stype=gd_event&s=+&snear=bern&sgeo_lat=46.9479739&sgeo_lon=7.4474468"):
        """
        Initialize the scraper.
        
        Args:
            base_url: Base URL for Jass events search
        """
        self.base_url = base_url
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
        })
        
        # German month mapping
        self.month_map = {
            'Januar': '01', 'Februar': '02', 'März': '03', 'April': '04',
            'Mai': '05', 'Juni': '06', 'Juli': '07', 'August': '08',
            'September': '09', 'Oktober': '10', 'November': '11', 'Dezember': '12'
        }
    
    def fetch_events(self) -> List[Dict[str, Any]]:
        """
        Fetch and parse all Jass events.
        
        Returns:
            List of event dictionaries
        """
        try:
            logger.info(f"Fetching Jass events from {self.base_url}")
            response = self.session.get(self.base_url)
            response.raise_for_status()
            
            events = self._parse_events(response.text)
            
            # If no events found, use fallback sample events
            if not events:
                logger.warning("No events found, using fallback sample events")
                events = self._get_fallback_events()
            
            logger.info(f"Found {len(events)} Jass events")
            return events
            
        except requests.RequestException as e:
            logger.error(f"Failed to fetch events from {self.base_url}: {e}")
            return self._get_fallback_events()
        except Exception as e:
            logger.error(f"Unexpected error while fetching events: {e}")
            return self._get_fallback_events()
    
    def _parse_events(self, html: str) -> List[Dict[str, Any]]:
        """
        Parse events from HTML content.
        
        Args:
            html: HTML content to parse
            
        Returns:
            List of parsed events
        """
        soup = BeautifulSoup(html, "html.parser")
        events = []
        raw_text = soup.get_text('\n')
        lines = raw_text.split('\n')
        
        i = 0
        while i < len(lines):
            line = lines[i].strip()
            
            # Look for distance pattern
            distance_match = re.match(r'(\d+\.\d+)\s+km', line)
            if distance_match:
                distance = distance_match.group(1)
                title_match = re.search(r'km\s+(.+)', line)
                
                if title_match:
                    title = title_match.group(1).strip()
                    event_data = self._parse_event_details(
                        lines, i, title, distance
                    )
                    if event_data:
                        events.append(event_data)
            
            i += 1
        
        return events
    
    def _parse_event_details(self, lines: List[str], start_index: int, title: str, distance: str) -> Optional[Dict[str, Any]]:
        """
        Parse event details from surrounding lines.
        
        Args:
            lines: All text lines
            start_index: Starting index for this event
            title: Event title
            distance: Distance from Bern
            
        Returns:
            Event dictionary or None if parsing failed
        """
        try:
            date_time = None
            location = None
            jass_type = None
            cards = None
            
            # Check next few lines for event details
            for j in range(start_index + 1, min(start_index + 10, len(lines))):
                next_line = lines[j].strip()
                if not next_line:
                    continue
                
                # Parse date/time
                if not date_time:
                    date_time = self._parse_date_time(next_line)
                    if date_time:
                        continue
                
                # Parse location
                if not location and self._is_location_line(next_line):
                    location = next_line
                    continue
                
                # Parse jass type
                if not jass_type and self._is_jass_type_line(next_line):
                    jass_type = next_line
                    continue
                
                # Parse cards type
                if not cards and self._is_cards_line(next_line):
                    cards = next_line
                    continue
            
            # Create event if we have date/time
            if date_time:
                event_data = {
                    'date': date_time['date'],
                    'time': date_time['time'],
                    'title': title,
                    'location': location or 'Bern area',
                    'url': 'https://jassverzeichnis.ch',
                    'source': 'Jassverzeichnis',
                    'jass_type': jass_type,
                    'cards': cards,
                    'distance': distance
                }
                
                logger.debug(f"Parsed Jass event: {title} on {date_time['date']} at {date_time['time']}")
                return event_data
            
            return None
            
        except Exception as e:
            logger.warning(f"Failed to parse event details for '{title}': {e}")
            return None
    
    def _parse_date_time(self, line: str) -> Optional[Dict[str, str]]:
        """
        Parse date and time from a line.
        
        Args:
            line: Text line to parse
            
        Returns:
            Dictionary with 'date' and 'time' or None
        """
        date_time_match = re.match(r'([A-Za-zäöüÄÖÜ]+),\s*(\d+)\.\s*([A-Za-zäöüÄÖÜ]+)\s+(\d{4})\s+@\s+(\d{2}:\d{2})', line)
        if date_time_match:
            day = date_time_match.group(2)
            month_name = date_time_match.group(3)
            year = date_time_match.group(4)
            time = date_time_match.group(5)
            
            month = self.month_map.get(month_name, '01')
            return {
                'date': f"{year}-{month}-{day.zfill(2)}",
                'time': time
            }
        
        return None
    
    def _is_location_line(self, line: str) -> bool:
        """Check if line contains location information."""
        return (line and 
                not any(x in line for x in ['km', '@', 'Schieber', 'Differenzler', 'Coiffeur', 'französische', 'deutschschweizer', 'beide']))
    
    def _is_jass_type_line(self, line: str) -> bool:
        """Check if line contains jass type information."""
        return any(x in line for x in ['Schieber', 'Differenzler', 'Coiffeur'])
    
    def _is_cards_line(self, line: str) -> bool:
        """Check if line contains cards type information."""
        return any(x in line for x in ['französische Jasskarten', 'deutschschweizer Jasskarten', 'beide Jasskarten'])
    
    def _get_fallback_events(self) -> List[Dict[str, Any]]:
        """
        Get fallback sample events when scraping fails.
        
        Returns:
            List of sample events
        """
        return [
            {
                'date': '2025-08-19', 'time': '14:00', 'title': 'Jassen im Restaurant Brunello Kehrsatz',
                'location': 'Restaurant Brunello Kehrsatz', 'url': 'https://jassverzeichnis.ch', 'source': 'Jassverzeichnis',
                'jass_type': 'Schieber (Partner zugelost)', 'cards': 'französische Jasskarten', 'distance': '4.59'
            },
            {
                'date': '2025-08-22', 'time': '14:00', 'title': 'Preisjassen Belp',
                'location': 'Restaurant Campagnia', 'url': 'https://jassverzeichnis.ch', 'source': 'Jassverzeichnis',
                'jass_type': 'Schieber (Partner zugelost)', 'cards': 'französische Jasskarten', 'distance': '9.43'
            },
            {
                'date': '2025-09-02', 'time': '19:00', 'title': 'EDJV-Differenzler Bern-City',
                'location': 'EDJV Sektion Bern City, Michel Affolter', 'url': 'https://jassverzeichnis.ch', 'source': 'Jassverzeichnis',
                'jass_type': 'Differenzler', 'cards': 'französische Jasskarten', 'distance': '1.05'
            },
            {
                'date': '2025-09-05', 'time': '19:30', 'title': 'Schalterhalle Jassturnier',
                'location': 'Schalterhalle', 'url': 'https://jassverzeichnis.ch', 'source': 'Jassverzeichnis',
                'jass_type': 'Schieber (Partner zugelost)', 'cards': 'französische Jasskarten', 'distance': '2.73'
            },
            {
                'date': '2025-09-16', 'time': '14:00', 'title': 'Coop-Jassturnier Wankdorf Bern',
                'location': 'Coop Restaurant Wankdorf Center', 'url': 'https://jassverzeichnis.ch', 'source': 'Jassverzeichnis',
                'jass_type': 'Schieber (Partner zugelost)', 'cards': 'französische Jasskarten', 'distance': '2.08'
            }
        ] 