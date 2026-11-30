import streamlit as st

from advisor import advise
from pawpal_system import Owner, Pet, Scheduler, Task

st.set_page_config(page_title="PawPal+", page_icon="🐾", layout="centered")

st.title("🐾 PawPal+")
st.caption("A pet care planner: add your pets, schedule their care, and see today's plan.")

# Streamlit reruns this script on every interaction, so the Owner lives in session_state.
if "owner" not in st.session_state:
    st.session_state.owner = Owner(name="Jordan")
owner: Owner = st.session_state.owner

st.subheader("Owner")
owner.name = st.text_input("Owner name", value=owner.name)

st.divider()

st.subheader("Add a Pet")
with st.form("add_pet_form", clear_on_submit=True):
    pet_name = st.text_input("Pet name")
    species = st.selectbox("Species", ["dog", "cat", "rabbit", "hamster", "guinea pig", "other"])
    if st.form_submit_button("Add pet"):
        if not pet_name.strip():
            st.error("Please enter a pet name.")
        elif any(p.name.lower() == pet_name.strip().lower() for p in owner.pets):
            st.error(f"You already have a pet named {pet_name.strip()}.")
        else:
            owner.add_pet(Pet(name=pet_name.strip(), species=species))
            st.success(f"Added {pet_name.strip()} the {species}.")

if owner.pets:
    st.write("Your pets:")
    st.table([{"Name": p.name, "Species": p.species, "Tasks": len(p.tasks)} for p in owner.pets])
else:
    st.info("No pets yet. Add one above.")

st.divider()

st.subheader("Schedule a Task")
if not owner.pets:
    st.info("Add a pet before scheduling tasks.")
else:
    with st.form("add_task_form", clear_on_submit=True):
        target = st.selectbox("Pet", [p.name for p in owner.pets])
        description = st.text_input("Task description", placeholder="Morning walk")
        col1, col2, col3, col4 = st.columns(4)
        with col1:
            task_time = st.time_input("Time")
        with col2:
            duration = st.number_input("Duration (min)", min_value=1, max_value=240, value=20)
        with col3:
            priority = st.selectbox("Priority", ["low", "medium", "high"], index=1)
        with col4:
            frequency = st.selectbox("Frequency", ["once", "daily", "weekly"])
        if st.form_submit_button("Add task"):
            if not description.strip():
                st.error("Please enter a task description.")
            else:
                pet = next(p for p in owner.pets if p.name == target)
                pet.add_task(
                    Task(
                        description=description.strip(),
                        time=task_time.strftime("%H:%M"),
                        frequency=frequency,
                        duration_minutes=int(duration),
                        priority=priority,
                    )
                )
                st.success(f"Added '{description.strip()}' for {target}.")

st.divider()

scheduler = Scheduler(owner)


def task_rows(entries):
    """Convert (pet, task) pairs into table rows for st.table."""
    return [
        {
            "Date": str(task.due_date),
            "Time": task.time,
            "Pet": pet.name,
            "Task": task.description,
            "Duration": f"{task.duration_minutes} min",
            "Priority": task.priority,
            "Repeats": task.frequency,
            "Done": "✅" if task.completed else "",
        }
        for pet, task in entries
    ]


st.subheader("Today's Schedule")
todays = scheduler.get_todays_schedule()
conflicts = scheduler.detect_conflicts()
if conflicts:
    st.warning(
        f"{len(conflicts)} scheduling conflict(s) found. Two tasks share the same start time, "
        "so you can't do both at once. Move one of them to a different time:"
    )
    for message in conflicts:
        st.warning(message, icon="⚠️")
elif todays:
    st.success("No conflicts. Your schedule is clear.")

if todays:
    st.table(task_rows(todays))
else:
    st.info("Nothing scheduled for today yet.")

st.divider()

st.subheader("🤖 Care Advisor")
st.caption(
    "Describe your pet or what you need. The advisor looks up care notes, asks Gemini for "
    "task ideas based only on those notes, and checks every idea before showing it. "
    "Nothing is added until you accept it."
)
if not owner.pets:
    st.info("Add a pet first so the advisor knows who it's planning for.")
else:
    with st.form("advisor_form"):
        advisor_pet = st.selectbox("Plan for", [p.name for p in owner.pets])
        advisor_query = st.text_area(
            "What do you need?",
            placeholder="I just adopted a 10-week-old puppy, what should I schedule?",
            max_chars=500,
        )
        ask = st.form_submit_button("Get suggestions")
    if ask:
        target_pet = next(p for p in owner.pets if p.name == advisor_pet)
        context = f"{target_pet.species} named {target_pet.name}. " if target_pet.species != "other" else ""
        with st.spinner("Searching care notes and asking Gemini..."):
            st.session_state.advice = (advisor_pet, advise(context + advisor_query, scheduler))

    if "advice" in st.session_state:
        advice_pet, advice = st.session_state.advice
        if advice.message:
            st.warning(advice.message)
        if advice.sources:
            with st.expander(f"Care notes retrieved ({len(advice.sources)})"):
                for snip in advice.sources:
                    st.markdown(f"**{snip.source_id}** (match score {snip.score:.0f})  \n{snip.text}")
        if advice.rejected:
            st.caption(f"🛡️ {len(advice.rejected)} suggestion(s) were blocked by validation: "
                       + "; ".join(advice.rejected))
        for i, s in enumerate(advice.suggestions):
            col_text, col_btns = st.columns([4, 1])
            with col_text:
                st.markdown(
                    f"**{s.time} · {s.description}** ({s.duration_minutes} min, {s.priority}, {s.frequency})  \n"
                    f"Source: `{s.source_id}` · Confidence: {s.confidence:.0%}"
                )
                for w in s.warnings:
                    st.warning(w, icon="⚠️")
            with col_btns:
                if st.button("Add", key=f"accept_{i}"):
                    next(p for p in owner.pets if p.name == advice_pet).add_task(s.to_task())
                    advice.suggestions.pop(i)
                    st.session_state.flash = f"Added '{s.description}' for {advice_pet}."
                    st.rerun()
                if st.button("Skip", key=f"skip_{i}"):
                    advice.suggestions.pop(i)
                    st.rerun()

st.divider()

st.subheader("Complete a Task")
if "flash" in st.session_state:
    st.success(st.session_state.pop("flash"))
pending = scheduler.sort_by_time(scheduler.filter_tasks(completed=False))
if pending:
    choice = st.selectbox(
        "Pending task",
        range(len(pending)),
        format_func=lambda i: (
            f"{pending[i][1].due_date} {pending[i][1].time} - "
            f"{pending[i][0].name}: {pending[i][1].description}"
        ),
    )
    if st.button("Mark complete"):
        pet, task = pending[choice]
        next_task = scheduler.mark_task_complete(pet, task)
        if next_task:
            st.session_state.flash = (
                f"Completed '{task.description}'. Next {task.frequency} occurrence "
                f"scheduled for {next_task.due_date} at {next_task.time}."
            )
        else:
            st.session_state.flash = f"Completed '{task.description}'."
        st.rerun()  # redraw the schedule above with the updated task
else:
    st.info("No pending tasks.")

st.divider()

st.subheader("Browse All Tasks")
if owner.pets:
    col_pet, col_status = st.columns(2)
    with col_pet:
        pet_filter = st.selectbox("Pet", ["All pets"] + [p.name for p in owner.pets])
    with col_status:
        status_filter = st.selectbox("Status", ["All", "Pending", "Completed"])
    completed_value = {"All": None, "Pending": False, "Completed": True}[status_filter]
    results = scheduler.sort_by_time(
        scheduler.filter_tasks(
            pet_name=None if pet_filter == "All pets" else pet_filter,
            completed=completed_value,
        )
    )
    if results:
        st.table(task_rows(results))
    else:
        st.info("No tasks match these filters.")
else:
    st.info("Add a pet to see tasks here.")
