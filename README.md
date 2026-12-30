# Classroom Allocation Agent

An open-source AI scheduling and classroom allocation assistant built with Python and Streamlit. It automatically assigns courses to optimal rooms using constraint satisfaction while preventing time, room, and instructor conflicts.

## Features
- **Automated Constraint-Satisfaction Allocation:** Enforces hard constraints (capacity, projector, wheelchair accessibility, specialized lab types) and optimizes soft preferences (room utilization efficiency, AC availability).
- **Conflict Detection:** Flags room overlaps and instructor double-bookings with clear diagnostic reasons.
- **Interactive Analytics:** Visualizes room utilization, building load, and room-type distribution.
- **Built-in Schedule Q&A Agent:** Answer natural language questions about conflicts, utilization, specific rooms, or instructor schedules.
- **Custom CSV Support:** Works out of the box with sample data or lets you upload your own `rooms.csv` and `courses.csv`.
- **CSV Export:** Download the final optimized schedule in one click.

## Tech Stack
- **Python 3.9+**
- **Streamlit** (Interactive Web UI)
- **pandas** (Data processing & analytics)

## Project Structure
```text
classroom_allocation_agent/
├── app.py                  # Streamlit web application
├── requirements.txt        # Python dependencies
├── README.md               # Project documentation
├── src/
│   ├── __init__.py
│   └── allocator.py        # Core allocation & Q&A engine
└── data/
    ├── rooms.csv           # Sample classroom inventory
    └── courses.csv         # Sample course requirements
```

## Setup & Run
1. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```
2. Launch the app:
   ```bash
   streamlit run app.py
   ```
3. Open your browser at `http://localhost:8501`.
