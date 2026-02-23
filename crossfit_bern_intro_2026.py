"""
Generate ICS file for CrossFit Bern Intro Course starting March 10, 2026.
7 sessions (Tue 19:00-20:00, Fri 18:00-19:00), no Good Friday (April 3).
"""

from src.utils.ics_generator import ICSGenerator

def main():
    generator = ICSGenerator(timezone='Europe/Zurich')

    generator.create_calendar(
        name="CrossFit Bern Intro Course",
        description="4-wöchiger Introkurs bei CrossFit Bern Wyler – Einführung ins CrossFit-Training",
        prodid="-//CrossFit Bern//Intro Course//"
    )

    description = (
        "CrossFit Bern – Intro Course\n"
        "Geführter Einstieg ins CrossFit-Training in kleiner Gruppe.\n"
        "Lerne die wichtigsten Bewegungen, korrekte Ausführung und individuelle Anpassungen.\n"
        "Kosten: CHF 125.–\n"
        "Ort: CrossFit Bern Wyler, Wylerringstrasse 36, 3014 Bern\n"
        "Tel: 079 438 12 30"
    )

    sessions = [
        {'date': '2026-03-10', 'time': '19:00', 'end_time': '20:00', 'nr': 1},  # Di
        {'date': '2026-03-13', 'time': '18:00', 'end_time': '19:00', 'nr': 2},  # Fr
        {'date': '2026-03-17', 'time': '19:00', 'end_time': '20:00', 'nr': 3},  # Di
        {'date': '2026-03-20', 'time': '18:00', 'end_time': '19:00', 'nr': 4},  # Fr
        {'date': '2026-03-24', 'time': '19:00', 'end_time': '20:00', 'nr': 5},  # Di
        {'date': '2026-03-27', 'time': '18:00', 'end_time': '19:00', 'nr': 6},  # Fr
        {'date': '2026-03-31', 'time': '19:00', 'end_time': '20:00', 'nr': 7},  # Di (letzte Einheit)
    ]

    for s in sessions:
        generator.add_event({
            'title': f"CrossFit Bern Intro Course ({s['nr']}/7)",
            'date': s['date'],
            'time': s['time'],
            'end_time': s['end_time'],
            'location': 'CrossFit Bern Wyler, Wylerringstrasse 36, 3014 Bern',
            'source': 'CrossFit Bern',
            'description': description,
        })

    filename = 'crossfit_bern_intro_2026.ics'
    if generator.save_to_file(filename):
        print(f"Created {filename} with {generator.get_event_count()} events")
    else:
        print(f"Failed to create {filename}")

if __name__ == '__main__':
    main()
