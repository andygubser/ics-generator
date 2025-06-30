"""
Event manager for coordinating all event scrapers
"""

from typing import List, Dict, Any
import logging
from .scrapers.drachenaescht_scraper import DracheNaechtScraper
from .scrapers.jass_scraper import JassScraper
from .scrapers.baern_spiut_scraper import BaernSpiutScraper
from .utils.ics_generator import ICSGenerator

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class EventManager:
    """Manages event collection from multiple sources and ICS generation."""
    
    def __init__(self):
        """Initialize the event manager with all scrapers."""
        self.drachenaescht_scraper = DracheNaechtScraper()
        self.jass_scraper = JassScraper()
        self.baern_spiut_scraper = BaernSpiutScraper()
        self.ics_generator = ICSGenerator()
    
    def collect_all_events(self) -> List[Dict[str, Any]]:
        """
        Collect events from all sources.
        
        Returns:
            List of all events from all sources
        """
        all_events = []
        
        # Collect DracheNäscht events
        logger.info("Collecting DracheNäscht events...")
        drache_events = self.drachenaescht_scraper.fetch_events()
        all_events.extend(drache_events)
        logger.info(f"Collected {len(drache_events)} DracheNäscht events")
        
        # Collect Jass events
        logger.info("Collecting Jass events...")
        jass_events = self.jass_scraper.fetch_events()
        all_events.extend(jass_events)
        logger.info(f"Collected {len(jass_events)} Jass events")
        
        # Collect BÄRN SPIUT! events
        logger.info("Collecting BÄRN SPIUT! events...")
        baern_spiut_events = self.baern_spiut_scraper.fetch_events()
        all_events.extend(baern_spiut_events)
        logger.info(f"Collected {len(baern_spiut_events)} BÄRN SPIUT! events")
        
        logger.info(f"Total events collected: {len(all_events)}")
        return all_events
    
    def generate_ics_file(self, events: List[Dict[str, Any]], filename: str = "all_bern_events.ics") -> bool:
        """
        Generate ICS file from collected events.
        
        Args:
            events: List of event dictionaries
            filename: Output filename
            
        Returns:
            bool: True if successful, False otherwise
        """
        try:
            # Create calendar
            self.ics_generator.create_calendar(
                name="Alle Events Bern",
                description="Alle Events aus DracheNäscht, Jassverzeichnis und BÄRN SPIUT!",
                prodid="-//All Bern Events//calendar//"
            )
            
            # Add events to calendar
            successful_events = 0
            for event in events:
                if self.ics_generator.add_event(event):
                    successful_events += 1
            
            logger.info(f"Successfully added {successful_events} out of {len(events)} events")
            
            # Save to file
            if self.ics_generator.save_to_file(filename):
                logger.info(f"ICS file saved successfully: {filename}")
                return True
            else:
                logger.error(f"Failed to save ICS file: {filename}")
                return False
                
        except Exception as e:
            logger.error(f"Error generating ICS file: {e}")
            return False
    
    def get_event_summary(self, events: List[Dict[str, Any]]) -> Dict[str, int]:
        """
        Get summary of events by source.
        
        Args:
            events: List of event dictionaries
            
        Returns:
            Dictionary with event counts by source
        """
        summary = {}
        for event in events:
            source = event.get('source', 'Unknown')
            summary[source] = summary.get(source, 0) + 1
        
        return summary
    
    def print_event_summary(self, events: List[Dict[str, Any]]) -> None:
        """
        Print a summary of collected events.
        
        Args:
            events: List of event dictionaries
        """
        summary = self.get_event_summary(events)
        
        print("\n" + "="*50)
        print("EVENT SUMMARY")
        print("="*50)
        
        for source, count in summary.items():
            print(f"{source}: {count} events")
        
        print(f"\nTotal events: {len(events)}")
        print("="*50)
        
        # Print some sample events
        print("\nSample events:")
        for i, event in enumerate(events[:5]):  # Show first 5 events
            print(f"  {i+1}. {event.get('date', 'N/A')} {event.get('time', 'N/A')} - {event.get('title', 'Untitled')} ({event.get('source', 'Unknown')})")
        
        if len(events) > 5:
            print(f"  ... and {len(events) - 5} more events") 