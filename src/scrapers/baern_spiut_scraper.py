"""
BÄRN SPIUT! events scraper
"""

from typing import List, Dict, Any
import logging

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class BaernSpiutScraper:
    """Scraper for BÄRN SPIUT! events from spielpraxis.ch"""
    
    def __init__(self):
        """Initialize the scraper."""
        self.event_url = "https://www.spielpraxis.ch/b%C3%A4rn-spiut"
    
    def fetch_events(self) -> List[Dict[str, Any]]:
        """
        Get BÄRN SPIUT! event data.
        
        Returns:
            List of event dictionaries
        """
        try:
            logger.info("Getting BÄRN SPIUT! event data")
            events = self._get_baern_spiut_event()
            logger.info(f"Found {len(events)} BÄRN SPIUT! events")
            return events
            
        except Exception as e:
            logger.error(f"Error getting BÄRN SPIUT! events: {e}")
            return []
    
    def _get_baern_spiut_event(self) -> List[Dict[str, Any]]:
        """
        Get the BÄRN SPIUT! 2025 event data.
        
        Returns:
            List containing the BÄRN SPIUT! event
        """
        return [{
            'date': '2025-09-13',
            'time': '11:00',
            'title': 'BÄRN SPIUT! 2025 - Das analoge Spielevent in Bern',
            'location': 'Villa Stucki, Seftigenstrasse 11, 3007 Bern, Switzerland',
            'url': self.event_url,
            'source': 'BÄRN SPIUT!',
            'end_time': '23:59',
            'description': (
                'BÄRN SPIUT! 2025\n'
                'Samstag, 13. September 2025, 11:00-24:00\n'
                'Villa Stucki, Seftigenstrasse 11, Bern\n'
                'Eintritt frei (Kollekte).\n'
                'Ein Tag voller Brettspiele, Outdoor-Spiele, Prototypen, Familienangebote, Food & Drinks, Ludothek, Spielkiosk und mehr!\n'
                'Infos: https://www.spielpraxis.ch/b%C3%A4rn-spiut\n'
                'Anreise: Tram Nr. 3 / Bus Nr. 10 (Haltestelle Eigerplatz). Keine Parkplätze vor Ort.'
            )
        }] 