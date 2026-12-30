"""
Classroom Allocation Agent - Interactive Streamlit Application
--------------------------------------------------------------
An open-source AI scheduling assistant that allocates courses to classrooms
using constraint satisfaction (capacity, accessibility, equipment, room type,
and instructor/time conflict detection) with an interactive dashboard and
built-in schedule Q&A agent.
"""

import os
import pandas as pd
import streamlit as st
from src.allocator import ClassroomAllocationAgent

st.set_page_config(
    page_title="Classroom Allocation Agent",
    page_icon="🏫",
    layout="wide"
)

DATA_DIR = os.path.join(os.path.dirname(__file__), "data")
DEFAULT_ROOMS_PATH = os.path.join(DATA_DIR, "rooms.csv")
DEFAULT_COURSES_PATH = os.path.join(DATA_DIR, "courses.csv")


@st.cache_data
def load_default_data():
    rooms = pd.read_csv(DEFAULT_ROOMS_PATH)
    courses = pd.read_csv(DEFAULT_COURSES_PATH)
    return rooms, courses


def main():
    st.title("🏫 Classroom Allocation Agent")
    st.caption("Intelligent constraint-satisfaction scheduler with conflict detection, utilization analytics, and Q&A.")

    # Sidebar for data upload / configuration
    st.sidebar.header("📂 Data Source")
    use_custom = st.sidebar.toggle("Upload custom CSV files", value=False)

    if use_custom:
        rooms_file = st.sidebar.file_uploader("Upload rooms.csv", type=["csv"])
        courses_file = st.sidebar.file_uploader("Upload courses.csv", type=["csv"])
        if rooms_file and courses_file:
            rooms_df = pd.read_csv(rooms_file)
            courses_df = pd.read_csv(courses_file)
        else:
            st.info("Please upload both `rooms.csv` and `courses.csv` in the sidebar, or turn off custom upload to use the sample dataset.")
            st.stop()
    else:
        rooms_df, courses_df = load_default_data()

    # Initialize and run agent
    agent = ClassroomAllocationAgent(rooms_df, courses_df)
    allocated_df, unallocated_df, metrics = agent.run_allocation()

    # Top KPI row
    col1, col2, col3, col4 = st.columns(4)
    col1.metric("Total Courses", metrics["total_courses"])
    col2.metric("Allocated", f"{metrics['allocated_count']} ({metrics['success_rate_pct']}%)")
    col3.metric("Unallocated / Conflicts", metrics["unallocated_count"])
    col4.metric("Avg. Room Utilization", f"{metrics['avg_utilization_pct']}%")

    # Main tabs
    tab_schedule, tab_conflicts, tab_rooms, tab_agent, tab_data = st.tabs([
        "📅 Allocation Schedule",
        "⚠️ Conflicts & Unallocated",
        "📊 Room Utilization",
        "💬 Ask the Agent",
        "🗂️ Raw Data"
    ])

    with tab_schedule:
        st.subheader("Optimized Classroom Assignments")
        if allocated_df.empty:
            st.warning("No courses could be allocated.")
        else:
            building_filter = st.multiselect(
                "Filter by Building",
                options=sorted(allocated_df["building"].unique()),
                default=sorted(allocated_df["building"].unique())
            )
            filtered = allocated_df[allocated_df["building"].isin(building_filter)]
            st.dataframe(filtered, use_container_width=True, hide_index=True)

            csv_bytes = filtered.to_csv(index=False).encode("utf-8")
            st.download_button(
                label="⬇️ Download Schedule CSV",
                data=csv_bytes,
                file_name="allocated_schedule.csv",
                mime="text/csv"
            )

    with tab_conflicts:
        st.subheader("Unallocated Courses & Conflict Diagnostics")
        if unallocated_df.empty:
            st.success("Zero conflicts! Every course was successfully assigned a room.")
        else:
            st.error(f"{len(unallocated_df)} course(s) could not be allocated.")
            st.dataframe(unallocated_df, use_container_width=True, hide_index=True)

    with tab_rooms:
        st.subheader("Room Utilization Overview")
        if not allocated_df.empty:
            util_by_room = allocated_df.groupby("room_id")["utilization_pct"].mean().sort_values(ascending=False)
            st.bar_chart(util_by_room)

            col_a, col_b = st.columns(2)
            with col_a:
                st.write("**Allocations by Room Type**")
                st.bar_chart(allocated_df["room_type"].value_counts())
            with col_b:
                st.write("**Allocations by Building**")
                st.bar_chart(allocated_df["building"].value_counts())
        else:
            st.info("No data available to chart.")

    with tab_agent:
        st.subheader("Ask the Allocation Agent")
        st.write("Query the current schedule in plain English (e.g., *'Which courses failed?'*, *'Show schedule for A-101'*, *'Utilization summary'*).")
        user_q = st.text_input("Your question", placeholder="e.g., Show schedule for Sharma")
        if user_q:
            answer = agent.chat_query(user_q, allocated_df, unallocated_df)
            st.markdown(answer)

    with tab_data:
        st.subheader("Input Datasets")
        c1, c2 = st.columns(2)
        with c1:
            st.write("**Rooms (`rooms.csv`)**")
            st.dataframe(rooms_df, use_container_width=True, hide_index=True)
        with c2:
            st.write("**Courses (`courses.csv`)**")
            st.dataframe(courses_df, use_container_width=True, hide_index=True)


if __name__ == "__main__":
    main()
