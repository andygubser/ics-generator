#!/usr/bin/env python3
"""
Main script for generating combined ICS file with all Bern events
"""

import sys
import os
import logging
from datetime import datetime

# Add src directory to Python path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'src'))

from src.event_manager import EventManager

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Prevent __pycache__ creation
sys.dont_write_bytecode = True


def main():
    """Main function to collect events and generate ICS file."""
    
    print("="*60)
    print("BERN EVENTS ICS GENERATOR")
    print("="*60)
    print(f"Started at: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print()
    
    try:
        # Initialize event manager
        event_manager = EventManager()
        
        # Collect all events
        print("Collecting events from all sources...")
        events = event_manager.collect_all_events()
        
        if not events:
            print("No events found. Exiting.")
            return False
        
        # Print event summary
        event_manager.print_event_summary(events)
        
        # Generate ICS file
        print("\nGenerating ICS file...")
        filename = "events_in_bern.ics"
        
        if event_manager.generate_ics_file(events, filename):
            print(f"\n✅ SUCCESS: ICS file '{filename}' has been created!")
            print(f"📅 Total events: {len(events)}")
            print(f"📁 File location: {os.path.abspath(filename)}")
            print("\nYou can now import this file into your calendar application.")
            return True
        else:
            print("\n❌ ERROR: Failed to generate ICS file.")
            return False
            
    except KeyboardInterrupt:
        print("\n\n⚠️  Operation cancelled by user.")
        return False
    except Exception as e:
        logger.error(f"Unexpected error: {e}")
        print(f"\n❌ ERROR: {e}")
        return False


if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1) 