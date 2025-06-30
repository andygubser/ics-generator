"""
ICS file generation utilities
"""

from datetime import datetime, timedelta
from icalendar import Calendar, Event
import pytz
from typing import List, Dict, Any, Optional


class ICSGenerator:
    """Handles ICS file generation with proper error handling and configuration."""
    
    def __init__(self, timezone: str = 'Europe/Zurich'):
        """
        Initialize ICS generator.
        
        Args:
            timezone: Timezone string (default: Europe/Zurich)
        """
        self.timezone = pytz.timezone(timezone)
        self.calendar = None
    
    def create_calendar(self, name: str, description: str, prodid: str) -> None:
        """
        Create a new calendar with metadata.
        
        Args:
            name: Calendar name
            description: Calendar description
            prodid: Product identifier
        """
        self.calendar = Calendar()
        self.calendar.add('prodid', prodid)
        self.calendar.add('version', '2.0')
        self.calendar.add('name', name)
        self.calendar.add('description', description)
    
    def add_event(self, event_data: Dict[str, Any]) -> bool:
        """
        Add an event to the calendar.
        
        Args:
            event_data: Dictionary containing event information
            
        Returns:
            bool: True if event was added successfully, False otherwise
        """
        if not self.calendar:
            raise ValueError("Calendar not initialized. Call create_calendar() first.")
        
        try:
            event = Event()
            
            # Parse date and time
            date_str = event_data.get('date')
            time_str = event_data.get('time')
            
            if not date_str or not time_str:
                print(f"Missing date or time for event: {event_data.get('title', 'Unknown')}")
                return False
            
            # Create datetime objects
            dt_start = datetime.strptime(f"{date_str} {time_str}", "%Y-%m-%d %H:%M")
            dt_start = self.timezone.localize(dt_start)
            
            # Handle end time
            end_time = event_data.get('end_time')
            if end_time:
                dt_end = datetime.strptime(f"{date_str} {end_time}", "%Y-%m-%d %H:%M")
                dt_end = self.timezone.localize(dt_end)
            else:
                # Estimate duration based on event type
                duration = self._estimate_duration(event_data)
                dt_end = dt_start + duration
            
            # Set event properties
            event.add('summary', event_data.get('title', 'Untitled Event'))
            event.add('dtstart', dt_start)
            event.add('dtend', dt_end)
            event.add('dtstamp', datetime.now(self.timezone))
            
            # Generate unique ID
            uid = self._generate_uid(event_data)
            event.add('uid', uid)
            
            # Add location
            location = event_data.get('location', 'Unknown location')
            event.add('location', location)
            
            # Add URL if available
            if event_data.get('url'):
                event.add('url', event_data['url'])
            
            # Add description
            description = self._create_description(event_data)
            event.add('description', description)
            
            self.calendar.add_component(event)
            return True
            
        except Exception as e:
            print(f"Error adding event {event_data.get('title', 'Unknown')}: {e}")
            return False
    
    def _estimate_duration(self, event_data: Dict[str, Any]) -> timedelta:
        """
        Estimate event duration based on event type and source.
        
        Args:
            event_data: Event data dictionary
            
        Returns:
            timedelta: Estimated duration
        """
        source = event_data.get('source', '').lower()
        title = event_data.get('title', '').lower()
        
        if source == 'drachenaescht':
            if "magic" in title:
                return timedelta(hours=3)
            elif "spielnacht" in title:
                return timedelta(hours=4)
            elif "tichu" in title:
                return timedelta(hours=6)
            else:
                return timedelta(hours=2)
        elif source == 'jassverzeichnis':
            return timedelta(hours=3)
        elif source == 'bärn spiut!':
            return timedelta(hours=12)
        else:
            return timedelta(hours=2)
    
    def _generate_uid(self, event_data: Dict[str, Any]) -> str:
        """
        Generate a unique identifier for the event.
        
        Args:
            event_data: Event data dictionary
            
        Returns:
            str: Unique identifier
        """
        source = event_data.get('source', 'unknown').lower().replace(' ', '').replace('!', '')
        date_str = event_data.get('date', '')
        time_str = event_data.get('time', '').replace(':', '')
        title_slug = event_data.get('title', 'event')[:20].lower().replace(' ', '-')
        
        return f"{source}-{date_str}-{time_str}-{title_slug}@bern-events"
    
    def _create_description(self, event_data: Dict[str, Any]) -> str:
        """
        Create event description with source-specific information.
        
        Args:
            event_data: Event data dictionary
            
        Returns:
            str: Formatted description
        """
        description = f"Event: {event_data.get('title', 'Untitled Event')}\n"
        description += f"Source: {event_data.get('source', 'Unknown')}\n"
        
        source = event_data.get('source', '').lower()
        
        if source == 'drachenaescht':
            description += f"Link: {event_data.get('url', 'https://fatamorgana.ch/anlaesse')}\n"
            description += f"Contact: dn@fatamorgana.ch\n"
            description += f"Phone: 031 311 26 57"
        elif source == 'jassverzeichnis':
            if event_data.get('jass_type'):
                description += f"Type: {event_data['jass_type']}\n"
            if event_data.get('cards'):
                description += f"Cards: {event_data['cards']}\n"
            if event_data.get('distance'):
                description += f"Distance: {event_data['distance']} km from Bern\n"
            description += f"Source: https://jassverzeichnis.ch\n"
            description += f"Contact: info@jassverzeichnis.ch"
        elif source == 'bärn spiut!':
            # Use custom description if provided
            if event_data.get('description'):
                return event_data['description']
            description += f"Link: {event_data.get('url', 'https://www.spielpraxis.ch/b%C3%A4rn-spiut')}\n"
            description += f"Contact: info@spielpraxis.ch"
        
        return description
    
    def save_to_file(self, filename: str) -> bool:
        """
        Save calendar to ICS file.
        
        Args:
            filename: Output filename
            
        Returns:
            bool: True if successful, False otherwise
        """
        if not self.calendar:
            raise ValueError("No calendar to save. Add events first.")
        
        try:
            with open(filename, 'wb') as f:
                f.write(self.calendar.to_ical())
            return True
        except Exception as e:
            print(f"Error saving calendar to {filename}: {e}")
            return False
    
    def get_event_count(self) -> int:
        """
        Get the number of events in the calendar.
        
        Returns:
            int: Number of events
        """
        if not self.calendar:
            return 0
        
        count = 0
        for component in self.calendar.walk():
            if component.name == 'VEVENT':
                count += 1
        
        return count 