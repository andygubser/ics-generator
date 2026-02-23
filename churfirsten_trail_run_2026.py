#!/usr/bin/env python3
"""
Script to generate ICS file for Churfirsten Trail Run 2026
"""

import sys
import os
from datetime import datetime, timedelta

# Add src directory to Python path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'src'))

from src.utils.ics_generator import ICSGenerator

def create_churfirsten_trail_run_ics():
    """Create ICS file for Churfirsten Trail Run 2026."""
    
    print("="*60)
    print("CHURFIRSTEN TRAIL RUN 2026 ICS GENERATOR")
    print("="*60)
    
    try:
        # Initialize ICS generator
        ics_gen = ICSGenerator(timezone='Europe/Zurich')
        
        # Create calendar
        ics_gen.create_calendar(
            name="Churfirsten Trail Run 2026",
            description="Churfirsten Trail Run 2026 - Let's run wild!",
            prodid="-//Churfirsten Trail Run//calendar//"
        )
        
        # Event data for Churfirsten Trail Run 2026
        event_data = {
            'title': 'Churfirsten Trail Run 2026',
            'date': '2026-08-29',
            'time': '08:00',  # Assuming start time at 8:00 AM
            'end_time': '18:00',  # Assuming end time at 6:00 PM
            'location': 'Toggenburg, Switzerland',
            'url': 'https://www.churfirsten-trailrun.ch',  # Placeholder URL
            'description': """Churfirsten Trail Run 2026

Let's run wild – wir sehen uns im Ziel!

Nach dem Trail ist vor dem Trail – am 29. August 2026 heisst es wieder:
"Let's run wild – wir sehen uns im Ziel!"

Wir freuen uns schon jetzt, euch im nächsten Jahr im Toggenburg begrüssen zu dürfen.

Event: Churfirsten Trail Run 2026
Location: Toggenburg, Switzerland
Date: August 29, 2026
Time: 8:00 AM - 6:00 PM

Save the Date! We'll see you at the finish line!""",
            'source': 'Churfirsten Trail Run'
        }
        
        # Add event to calendar
        if ics_gen.add_event(event_data):
            print("✅ Event added successfully to calendar")
        else:
            print("❌ Failed to add event to calendar")
            return False
        
        # Save to file
        filename = "churfirsten_trail_run_2026.ics"
        if ics_gen.save_to_file(filename):
            print(f"\n✅ SUCCESS: ICS file '{filename}' has been created!")
            print(f"📅 Event: {event_data['title']}")
            print(f"📅 Date: {event_data['date']}")
            print(f"⏰ Time: {event_data['time']} - {event_data['end_time']}")
            print(f"📍 Location: {event_data['location']}")
            print(f"📁 File location: {os.path.abspath(filename)}")
            print("\nYou can now import this file into your calendar application.")
            return True
        else:
            print("\n❌ ERROR: Failed to save ICS file.")
            return False
            
    except Exception as e:
        print(f"\n❌ ERROR: {e}")
        return False

if __name__ == "__main__":
    success = create_churfirsten_trail_run_ics()
    sys.exit(0 if success else 1)

