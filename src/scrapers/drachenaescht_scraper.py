"""
DracheNäscht events scraper
"""

import re
import requests
from bs4 import BeautifulSoup
from typing import List, Dict, Any, Optional
import logging

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class DracheNaechtScraper:
    """Scraper for DracheNäscht events from fatamorgana.ch"""
    
    def __init__(self, base_url: str = "https://fatamorgana.ch/anlaesse"):
        """
        Initialize the scraper.
        
        Args:
            base_url: Base URL for DracheNäscht events
        """
        self.base_url = base_url
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
        })
    
    def fetch_events(self) -> List[Dict[str, Any]]:
        """
        Fetch and parse all DracheNäscht events.
        
        Returns:
            List of event dictionaries
        """
        try:
            logger.info(f"Fetching events from {self.base_url}")
            response = self.session.get(self.base_url)
            response.raise_for_status()
            
            events = self._parse_events(response.text)
            logger.info(f"Found {len(events)} DracheNäscht events")
            return events
            
        except requests.RequestException as e:
            logger.error(f"Failed to fetch events from {self.base_url}: {e}")
            return []
        except Exception as e:
            logger.error(f"Unexpected error while fetching events: {e}")
            return []
    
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
        current_month = None
        current_year = None
        
        # Find all potential event containers
        for tag in soup.find_all(['h2', 'li', 'h3', 'h4', 'h5', 'h6', 'p', 'div']):
            text = tag.get_text(strip=True)
            
            # Match month/year headers
            month_match = re.match(r"([A-Za-zäöüÄÖÜ]+)\s+(20\d{2})", text)
            if month_match:
                current_month = month_match.group(1)
                current_year = month_match.group(2)
                logger.debug(f"Found month: {current_month} {current_year}")
                continue
            
            # Match event lines
            event_match = re.match(r"[A-Za-zäöüÄÖÜ]+,\s*(\d{2})\.(\d{2})\.\s*(\d{2}:\d{2}):(.+)", text)
            if event_match and current_month and current_year:
                event_data = self._parse_event_line(
                    event_match, tag, current_year, current_month
                )
                if event_data:
                    events.append(event_data)
        
        return events
    
    def _parse_event_line(self, match, tag, year: str, month: str) -> Optional[Dict[str, Any]]:
        """
        Parse a single event line.
        
        Args:
            match: Regex match object
            tag: BeautifulSoup tag containing the event
            year: Current year
            month: Current month
            
        Returns:
            Event dictionary or None if parsing failed
        """
        try:
            day = match.group(1)
            month_num = match.group(2)
            time = match.group(3)
            title = match.group(4).strip()
            
            # Extract link
            link = self._extract_link(tag, title)
            
            # Extract location
            location = self._extract_location(title)
            
            # Create event data
            event_data = {
                "date": f"{year}-{month_num}-{day}",
                "time": time,
                "title": title,
                "location": location,
                "url": link,
                "source": "DracheNäscht"
            }
            
            logger.debug(f"Parsed event: {title} on {event_data['date']} at {time}")
            return event_data
            
        except Exception as e:
            logger.warning(f"Failed to parse event line: {e}")
            return None
    
    def _extract_link(self, tag, title: str) -> str:
        """
        Extract event link from tag or generate based on title.
        
        Args:
            tag: BeautifulSoup tag
            title: Event title
            
        Returns:
            Event URL
        """
        # Try to find link in the tag
        a_tag = tag.find('a', href=True)
        if a_tag:
            link = a_tag['href']
            if not link.startswith('http'):
                link = 'https://fatamorgana.ch' + link
            return link
        
        # Generate link based on event type
        title_lower = title.lower()
        if "dragon's guild" in title_lower or "dgb" in title_lower:
            return "https://fatamorgana.ch/anlaesse/rollenspiele"
        elif "magic" in title_lower:
            return "https://fatamorgana.ch/anlaesse/kartenspiele"
        elif "tichu" in title_lower:
            return "https://fatamorgana.ch/anlaesse/tichu"
        elif "spielnacht" in title_lower:
            return "https://fatamorgana.ch/anlaesse/spielnacht"
        elif "star wars" in title_lower:
            return "https://fatamorgana.ch/anlaesse/kartenspiele"
        else:
            return "https://fatamorgana.ch/anlaesse"
    
    def _extract_location(self, title: str) -> str:
        """
        Extract location from event title.
        
        Args:
            title: Event title
            
        Returns:
            Location string
        """
        # Default location
        default_location = 'DracheNäscht, Rathausgasse 52, 3011 Bern, Switzerland'
        
        # Try to extract location from title
        loc_match = re.search(r'im ([^,]+)$', title)
        if loc_match:
            return loc_match.group(1)
        
        return default_location 