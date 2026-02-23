"""
Generate ICS file for HFW events 2026
"""

from src.utils.ics_generator import ICSGenerator
from datetime import datetime

def main():
    generator = ICSGenerator(timezone='Europe/Zurich')
    
    generator.create_calendar(
        name="HFW Events 2026",
        description="HFW Dozierendenanlässe, Meetings und Diplomfeiern 2026",
        prodid="-//HFW Events//calendar//"
    )
    
    events = [
        {
            'title': 'HFWI-Dozierendenanlass (nur Wirtschaftsinformatik)',
            'date': '2026-03-20',
            'time': '17:00',
            'location': 'Bern',
            'source': 'HFW',
            'end_time': '19:00'
        },
        {
            'title': 'HFW-Dozierendenmeeting',
            'date': '2026-04-01',
            'time': '17:30',
            'location': 'online',
            'source': 'HFW',
            'end_time': '19:00'
        },
        {
            'title': 'Diplomfeier Frühling HFW-2304',
            'date': '2026-05-01',
            'time': '17:30',
            'location': 'Eventfabrik Bern',
            'source': 'HFW',
            'end_time': '20:00'
        },
        {
            'title': 'HFW-Abendessen',
            'date': '2026-06-12',
            'time': '18:00',
            'location': 'Süder Bern',
            'source': 'HFW',
            'end_time': '21:00'
        },
        {
            'title': 'Diplomfeier Herbst HFW-2310',
            'date': '2026-10-16',
            'time': '17:30',
            'location': 'Eventfabrik Bern',
            'source': 'HFW',
            'end_time': '20:00'
        }
    ]
    
    for event in events:
        generator.add_event(event)
    
    filename = 'hfw_events_2026.ics'
    if generator.save_to_file(filename):
        print(f"Successfully created {filename} with {generator.get_event_count()} events")
    else:
        print(f"Failed to create {filename}")

if __name__ == '__main__':
    main()

