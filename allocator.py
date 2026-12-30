"""
Core Classroom Allocation Engine.
Uses a heuristic constraint-satisfaction and weighted scoring algorithm to
assign courses to optimal rooms while preventing time/instructor/room conflicts.
"""

from typing import Dict, List, Tuple, Any
import pandas as pd


class ClassroomAllocationAgent:
    """Intelligent agent that allocates classrooms to courses with zero hard conflicts."""

    def __init__(self, rooms_df: pd.DataFrame, courses_df: pd.DataFrame):
        self.rooms_df = rooms_df.copy()
        self.courses_df = courses_df.copy()
        # Normalize boolean columns
        for col in ["has_projector", "has_ac", "is_accessible"]:
            if col in self.rooms_df.columns:
                self.rooms_df[col] = self.rooms_df[col].astype(str).str.lower().isin(["true", "1", "yes"])
        for col in ["needs_projector", "needs_ac", "needs_accessible"]:
            if col in self.courses_df.columns:
                self.courses_df[col] = self.courses_df[col].astype(str).str.lower().isin(["true", "1", "yes"])

    def _parse_slot(self, time_str: str, duration: int) -> List[str]:
        """Expand a start time like 'Mon 09:00' and duration into hourly slot tokens."""
        parts = str(time_str).strip().split()
        if len(parts) != 2:
            return [str(time_str)]
        day, hhmm = parts
        hour = int(hhmm.split(":")[0])
        return [f"{day} {h:02d}:00" for h in range(hour, hour + int(duration))]

    def score_room(self, course: pd.Series, room: pd.Series) -> Tuple[bool, float, List[str]]:
        """
        Evaluate a room for a given course.
        Returns: (is_feasible, score, reasons)
        """
        reasons = []
        # Hard constraint 1: Capacity
        if room["capacity"] < course["expected_students"]:
            return False, -1.0, ["Insufficient capacity"]

        # Hard constraint 2: Accessibility
        if course["needs_accessible"] and not room["is_accessible"]:
            return False, -1.0, ["Not wheelchair accessible"]

        # Hard constraint 3: Projector
        if course["needs_projector"] and not room["has_projector"]:
            return False, -1.0, ["Missing projector"]

        # Hard constraint 4: Exact room type for specialized labs
        specialized_types = {"Computer Lab", "Electronics Lab"}
        if course["required_type"] in specialized_types and room["room_type"] != course["required_type"]:
            return False, -1.0, [f"Requires {course['required_type']}"]

        # Soft scoring (higher is better, max ~100)
        score = 50.0

        # Room type match bonus
        if room["room_type"] == course["required_type"]:
            score += 25.0
            reasons.append("Exact room type match")
        else:
            score += 5.0
            reasons.append(f"Alternative type ({room['room_type']})")

        # Utilization efficiency bonus (avoid wasting huge rooms on tiny classes)
        utilization = course["expected_students"] / room["capacity"]
        score += utilization * 20.0
        reasons.append(f"Utilization: {utilization:.0%}")

        # AC preference
        if course["needs_ac"]:
            if room["has_ac"]:
                score += 5.0
                reasons.append("AC available")
            else:
                score -= 10.0
                reasons.append("No AC (preferred)")

        return True, round(score, 2), reasons

    def run_allocation(self) -> Tuple[pd.DataFrame, pd.DataFrame, Dict[str, Any]]:
        """
        Run the allocation agent across all courses.
        Returns:
            allocated_df: Successfully assigned courses
            unallocated_df: Courses that could not be placed due to constraints/conflicts
            metrics: Summary KPIs
        """
        # Sort courses by difficulty: specialized labs first, then largest capacity, then accessibility
        courses_sorted = self.courses_df.copy()
        courses_sorted["is_lab"] = courses_sorted["required_type"].isin(["Computer Lab", "Electronics Lab"]).astype(int)
        courses_sorted = courses_sorted.sort_values(
            by=["is_lab", "expected_students", "needs_accessible"],
            ascending=[False, False, False]
        )

        # Track occupied (room_id, slot) and (instructor, slot)
        room_schedule = set()
        instructor_schedule = set()

        allocated = []
        unallocated = []

        for _, course in courses_sorted.iterrows():
            slots = self._parse_slot(course["preferred_time"], course["duration_hours"])

            # Check instructor conflict
            if any((course["instructor"], s) in instructor_schedule for s in slots):
                unallocated.append({
                    **course.to_dict(),
                    "reason": f"Instructor conflict ({course['instructor']} already booked at {course['preferred_time']})"
                })
                continue

            best_room = None
            best_score = -1.0
            best_reasons = []

            for _, room in self.rooms_df.iterrows():
                # Check room time conflict
                if any((room["room_id"], s) in room_schedule for s in slots):
                    continue

                feasible, score, reasons = self.score_room(course, room)
                if feasible and score > best_score:
                    best_score = score
                    best_room = room
                    best_reasons = reasons

            if best_room is not None:
                for s in slots:
                    room_schedule.add((best_room["room_id"], s))
                    instructor_schedule.add((course["instructor"], s))

                util = course["expected_students"] / best_room["capacity"]
                allocated.append({
                    "course_id": course["course_id"],
                    "course_name": course["course_name"],
                    "instructor": course["instructor"],
                    "time_slot": course["preferred_time"],
                    "duration_hrs": course["duration_hours"],
                    "students": course["expected_students"],
                    "room_id": best_room["room_id"],
                    "building": best_room["building"],
                    "room_type": best_room["room_type"],
                    "room_capacity": best_room["capacity"],
                    "utilization_pct": round(util * 100, 1),
                    "match_score": best_score,
                    "notes": "; ".join(best_reasons)
                })
            else:
                unallocated.append({
                    "course_id": course["course_id"],
                    "course_name": course["course_name"],
                    "instructor": course["instructor"],
                    "preferred_time": course["preferred_time"],
                    "expected_students": course["expected_students"],
                    "required_type": course["required_type"],
                    "reason": "No available room satisfies hard constraints (capacity/type/accessibility/time)"
                })

        allocated_df = pd.DataFrame(allocated)
        unallocated_df = pd.DataFrame(unallocated)

        total_courses = len(self.courses_df)
        placed = len(allocated_df)
        avg_util = round(allocated_df["utilization_pct"].mean(), 1) if not allocated_df.empty else 0.0
        avg_score = round(allocated_df["match_score"].mean(), 1) if not allocated_df.empty else 0.0

        metrics = {
            "total_courses": total_courses,
            "allocated_count": placed,
            "unallocated_count": len(unallocated_df),
            "success_rate_pct": round((placed / total_courses) * 100, 1) if total_courses else 0.0,
            "avg_utilization_pct": avg_util,
            "avg_match_score": avg_score,
        }

        return allocated_df, unallocated_df, metrics

    def chat_query(self, query: str, allocated_df: pd.DataFrame, unallocated_df: pd.DataFrame) -> str:
        """Simple rule-based natural language assistant over the allocation results."""
        q = query.lower().strip()
        if not q:
            return "Ask me about unallocated courses, room utilization, specific rooms (e.g., 'A-101'), or instructors!"

        if "unallocated" in q or "conflict" in q or "fail" in q or "missing" in q:
            if unallocated_df.empty:
                return "All courses were successfully allocated with zero conflicts!"
            lines = ["**Unallocated Courses:**"]
            for _, row in unallocated_df.iterrows():
                lines.append(f"- **{row['course_id']} ({row['course_name']})**: {row['reason']}")
            return "
".join(lines)

        if "utilization" in q or "efficiency" in q or "summary" in q:
            if allocated_df.empty:
                return "No courses have been allocated yet."
            avg_u = allocated_df["utilization_pct"].mean()
            best = allocated_df.loc[allocated_df["utilization_pct"].idxmax()]
            return (
                f"Average room utilization is **{avg_u:.1f}%** across **{len(allocated_df)}** allocated courses. "
                f"The tightest fit is **{best['course_id']}** in **{best['room_id']}** ({best['utilization_pct']}% full)."
            )

        # Check if query mentions a room_id
        for room_id in self.rooms_df["room_id"].unique():
            if room_id.lower() in q:
                sub = allocated_df[allocated_df["room_id"] == room_id]
                if sub.empty:
                    return f"Room **{room_id}** currently has no classes assigned."
                items = [f"- {r['time_slot']} ({r['duration_hrs']}h): **{r['course_id']}** ({r['instructor']})" for _, r in sub.iterrows()]
                return f"**Schedule for {room_id}:**
" + "
".join(items)

        # Check if query mentions an instructor
        for inst in self.courses_df["instructor"].unique():
            last_name = inst.split()[-1].lower()
            if last_name in q or inst.lower() in q:
                sub = allocated_df[allocated_df["instructor"] == inst]
                if sub.empty:
                    return f"No allocated classes found for **{inst}**."
                items = [f"- {r['time_slot']}: **{r['course_id']}** in **{r['room_id']}**" for _, r in sub.iterrows()]
                return f"**Schedule for {inst}:**
" + "
".join(items)

        return (
            "I can answer questions about:
"
            "- **Unallocated / conflicting** courses
"
            "- **Utilization** & efficiency summary
"
            "- Any specific **room** (e.g., `Where is A-101 used?`)
"
            "- Any **instructor** (e.g., `Schedule for Sharma`)"
        )
