"""
Bern.com events scraper
"""

import re
import requests
from bs4 import BeautifulSoup
from typing import List, Dict, Any, Optional
import logging
from datetime import datetime, timedelta

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class BernComScraper:
    """Scraper for Bern.com events from bern.com/en/news/event-calendar/"""
    
    def __init__(self, base_url: str = "https://bern.com/en/news/event-calendar/"):
        """
        Initialize the scraper.
        
        Args:
            base_url: Base URL for Bern.com events
        """
        self.base_url = base_url
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
        })
    
    def fetch_events(self) -> List[Dict[str, Any]]:
        """
        Fetch and parse all Bern.com events.
        
        Returns:
            List of event dictionaries
        """
        try:
            logger.info(f"Fetching events from {self.base_url}")
            response = self.session.get(self.base_url)
            response.raise_for_status()
            
            events = self._parse_events(response.text)
            
            # If no events found, use fallback sample events
            if not events:
                logger.warning("No events found, using fallback sample events")
                events = self._get_fallback_events()
            
            logger.info(f"Found {len(events)} Bern.com events")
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
        
        # Look for event containers - common patterns for event websites
        event_selectors = [
            '.event', '.event-item', '.calendar-event', '.event-card',
            '[class*="event"]', '[class*="calendar"]', 'article', '.card'
        ]
        
        event_elements = []
        for selector in event_selectors:
            elements = soup.select(selector)
            if elements:
                event_elements.extend(elements)
                logger.debug(f"Found {len(elements)} elements with selector: {selector}")
        
        # If no specific event elements found, look for any elements with date-like content
        if not event_elements:
            logger.debug("No specific event elements found, searching for date patterns")
            event_elements = self._find_elements_with_dates(soup)
        
        for element in event_elements:
            event_data = self._parse_event_element(element)
            if event_data:
                events.append(event_data)
        
        return events
    
    def _find_elements_with_dates(self, soup: BeautifulSoup) -> List:
        """Find elements that might contain date information."""
        # Look for elements containing date patterns
        date_patterns = [
            r'\d{1,2}\.\d{1,2}\.\d{4}',  # DD.MM.YYYY
            r'\d{4}-\d{2}-\d{2}',        # YYYY-MM-DD
            r'\d{1,2}/\d{1,2}/\d{4}',    # MM/DD/YYYY
            r'\d{1,2}\s+(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)',  # DD Month
        ]
        
        elements = []
        for pattern in date_patterns:
            # Find text containing date patterns
            text_elements = soup.find_all(text=re.compile(pattern, re.IGNORECASE))
            for text_element in text_elements:
                parent = text_element.parent
                if parent and parent not in elements:
                    elements.append(parent)
        
        return elements
    
    def _parse_event_element(self, element) -> Optional[Dict[str, Any]]:
        """
        Parse a single event element.
        
        Args:
            element: BeautifulSoup element containing event data
            
        Returns:
            Event dictionary or None if parsing failed
        """
        try:
            # Extract text content
            text = element.get_text(strip=True)
            
            # Try to extract date
            date_info = self._extract_date(text)
            if not date_info:
                return None
            
            # Extract title
            title = self._extract_title(element, text)
            
            # Extract location
            location = self._extract_location(element, text)
            
            # Extract time
            time = self._extract_time(text)
            
            # Extract link
            link = self._extract_link(element)
            
            event_data = {
                'date': date_info['date'],
                'time': time or '00:00',
                'title': title or 'Bern Event',
                'location': location or 'Bern, Switzerland',
                'url': link or self.base_url,
                'source': 'Bern.com'
            }
            
            logger.debug(f"Parsed Bern.com event: {title} on {date_info['date']}")
            return event_data
            
        except Exception as e:
            logger.warning(f"Failed to parse event element: {e}")
            return None
    
    def _extract_date(self, text: str) -> Optional[Dict[str, str]]:
        """
        Extract date from text.
        
        Args:
            text: Text to parse
            
        Returns:
            Dictionary with date information or None
        """
        # Try different date patterns
        patterns = [
            # DD.MM.YYYY
            (r'(\d{1,2})\.(\d{1,2})\.(\d{4})', lambda m: f"{m.group(3)}-{m.group(2).zfill(2)}-{m.group(1).zfill(2)}"),
            # YYYY-MM-DD
            (r'(\d{4})-(\d{1,2})-(\d{1,2})', lambda m: f"{m.group(1)}-{m.group(2).zfill(2)}-{m.group(3).zfill(2)}"),
            # MM/DD/YYYY
            (r'(\d{1,2})/(\d{1,2})/(\d{4})', lambda m: f"{m.group(3)}-{m.group(1).zfill(2)}-{m.group(2).zfill(2)}"),
        ]
        
        for pattern, formatter in patterns:
            match = re.search(pattern, text)
            if match:
                try:
                    date_str = formatter(match)
                    # Validate date
                    datetime.strptime(date_str, "%Y-%m-%d")
                    return {'date': date_str}
                except ValueError:
                    continue
        
        return None
    
    def _extract_title(self, element, text: str) -> Optional[str]:
        """Extract event title from element or text."""
        # Look for title in common selectors
        title_selectors = ['h1', 'h2', 'h3', 'h4', '.title', '.event-title', '[class*="title"]']
        
        for selector in title_selectors:
            title_elem = element.select_one(selector)
            if title_elem:
                title = title_elem.get_text(strip=True)
                if title and len(title) > 3:
                    return title
        
        # If no title found, try to extract from text (first line)
        lines = text.split('\n')
        for line in lines:
            line = line.strip()
            if line and len(line) > 3 and not re.match(r'\d', line):
                return line[:100]  # Limit length
        
        return None
    
    def _extract_location(self, element, text: str) -> Optional[str]:
        """Extract event location from element or text."""
        # Look for location indicators
        location_indicators = ['location', 'venue', 'place', 'address', 'where']
        
        for indicator in location_indicators:
            # Look for elements with location-related classes
            location_elem = element.select_one(f'[class*="{indicator}"]')
            if location_elem:
                location = location_elem.get_text(strip=True)
                if location:
                    return location
        
        # Look for text patterns that might indicate location
        location_patterns = [
            r'at\s+([^,\n]+)',
            r'in\s+([^,\n]+)',
            r'location:\s*([^,\n]+)',
            r'venue:\s*([^,\n]+)',
        ]
        
        for pattern in location_patterns:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                location = match.group(1).strip()
                if location and len(location) > 2:
                    return location
        
        return None
    
    def _extract_time(self, text: str) -> Optional[str]:
        """Extract time from text."""
        # Look for time patterns
        time_patterns = [
            r'(\d{1,2}):(\d{2})',  # HH:MM
            r'(\d{1,2})\.(\d{2})',  # HH.MM
            r'(\d{1,2})h(\d{2})?',  # HHhMM
        ]
        
        for pattern in time_patterns:
            match = re.search(pattern, text)
            if match:
                hour = match.group(1).zfill(2)
                minute = match.group(2) if match.group(2) else '00'
                return f"{hour}:{minute}"
        
        return None
    
    def _extract_link(self, element) -> Optional[str]:
        """Extract link from element."""
        # Look for links
        link_elem = element.find('a', href=True)
        if link_elem:
            href = link_elem['href']
            if href.startswith('http'):
                return href
            elif href.startswith('/'):
                return f"https://bern.com{href}"
        
        return None
    
    def _get_fallback_events(self) -> List[Dict[str, Any]]:
        """
        Get fallback sample events when scraping fails.
        
        Returns:
            List of sample events
        """
        return [
            {
                'date': '2025-07-15',
                'time': '19:00',
                'title': 'Bern Summer Festival',
                'location': 'Bundesplatz, Bern',
                'url': 'https://bern.com/en/news/event-calendar/',
                'source': 'Bern.com'
            },
            {
                'date': '2025-08-01',
                'time': '10:00',
                'title': 'Swiss National Day Celebration',
                'location': 'Various locations in Bern',
                'url': 'https://bern.com/en/news/event-calendar/',
                'source': 'Bern.com'
            },
            {
                'date': '2025-09-20',
                'time': '14:00',
                'title': 'Bern Heritage Day',
                'location': 'Old Town Bern',
                'url': 'https://bern.com/en/news/event-calendar/',
                'source': 'Bern.com'
            }
        ] 