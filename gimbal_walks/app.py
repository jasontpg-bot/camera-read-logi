"""Streamlit application for tracking leader gimbal walks."""

from __future__ import annotations

from datetime import date, timedelta

import pandas as pd
import plotly.express as px
import streamlit as st

from gimbal_walks.config_loader import GimbalWalkConfig, load_config
from gimbal_walks.database import Database


def _init_state(config: GimbalWalkConfig) -> Database:
  db = Database(config.database_path)
  db.seed_if_empty(config.areas, config.leaders)
  return db


def _compliance_status(count: int, target_min: int, target_max: int) -> str:
  if count < target_min:
    return "Below target"
  if count > target_max:
    return "Above target"
  return "On target"


def _render_log_visit(db: Database, config: GimbalWalkConfig) -> None:
  st.subheader("Log a visit")
  st.caption(
    f"Leaders should complete {config.weekly_target.min}–{config.weekly_target.max} "
    "area visits per week."
  )

  areas = db.list_areas()
  leaders = db.list_leaders()

  if not areas:
    st.warning("Add at least one area before logging visits.")
    return
  if not leaders:
    st.warning("Add at least one leader before logging visits.")
    return

  with st.form("log_visit_form", clear_on_submit=True):
    col1, col2 = st.columns(2)
    with col1:
      leader_name = st.selectbox("Leader", [leader.name for leader in leaders])
      visited_at = st.date_input("Visit date", value=date.today(), max_value=date.today())
    with col2:
      area_name = st.selectbox("Area visited", [area.name for area in areas])
      notes = st.text_area(
        "What happened / interaction notes",
        placeholder="Describe the conversation, observations, or follow-ups from this visit.",
        height=120,
      )

    submitted = st.form_submit_button("Save visit", type="primary", use_container_width=True)
    if submitted:
      leader = next(leader for leader in leaders if leader.name == leader_name)
      area = next(area for area in areas if area.name == area_name)
      visit_id = db.record_visit(area.id, leader.id, visited_at, notes)
      st.success(f"Visit recorded (ID {visit_id}).")


def _render_recent_visits(db: Database) -> None:
  st.subheader("Recent visits")
  visits = db.list_visits(limit=25)
  if not visits:
    st.info("No visits logged yet.")
    return

  rows = [
    {
      "Date": visit.visited_at.isoformat(),
      "Leader": visit.leader_name,
      "Area": visit.area_name,
      "Notes": visit.notes,
    }
    for visit in visits
  ]
  st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)


def _render_dashboard(db: Database, config: GimbalWalkConfig) -> None:
  st.subheader("Visit analytics")

  weekly = db.visits_per_week(weeks=12)
  by_area = db.visits_per_area()
  leader_weekly = db.weekly_leader_summary(weeks=8)

  col1, col2, col3 = st.columns(3)
  total_visits = sum(item["visit_count"] for item in by_area)
  col1.metric("Total visits", total_visits)
  col2.metric("Active areas", len(db.list_areas()))
  col3.metric("Active leaders", len(db.list_leaders()))

  chart_col1, chart_col2 = st.columns(2)

  with chart_col1:
    st.markdown("#### Visits per week")
    if weekly:
      weekly_df = pd.DataFrame(weekly)
      weekly_df["week_start"] = pd.to_datetime(weekly_df["week_start"])
      fig = px.bar(
        weekly_df,
        x="week_start",
        y="visit_count",
        labels={"week_start": "Week starting", "visit_count": "Visits"},
        text="visit_count",
      )
      fig.update_traces(textposition="outside")
      fig.update_layout(
        xaxis_title="Week",
        yaxis_title="Visits",
        showlegend=False,
        margin=dict(t=30, b=30),
      )
      st.plotly_chart(fig, use_container_width=True)
    else:
      st.info("No weekly visit data yet.")

  with chart_col2:
    st.markdown("#### Total visits per area")
    if by_area:
      area_df = pd.DataFrame(by_area)
      fig = px.bar(
        area_df,
        x="area_name",
        y="visit_count",
        labels={"area_name": "Area", "visit_count": "Total visits"},
        text="visit_count",
      )
      fig.update_traces(textposition="outside")
      fig.update_layout(
        xaxis_title="",
        yaxis_title="Visits",
        showlegend=False,
        margin=dict(t=30, b=30),
      )
      fig.update_xaxes(tickangle=-35)
      st.plotly_chart(fig, use_container_width=True)
    else:
      st.info("No area visit data yet.")

  st.markdown("#### Weekly compliance by leader")
  st.caption(
    f"Target: {config.weekly_target.min}–{config.weekly_target.max} visits per week."
  )

  if leader_weekly:
    compliance_rows = []
    for row in leader_weekly:
      status = _compliance_status(
        int(row["visit_count"]),
        config.weekly_target.min,
        config.weekly_target.max,
      )
      status_icon = {"Below target": "🔴", "On target": "🟢", "Above target": "🟡"}[status]
      compliance_rows.append(
        {
          "Week starting": row["week_start"],
          "Leader": row["leader_name"],
          "Visits": row["visit_count"],
          "Status": f"{status_icon} {status}",
        }
      )

    compliance_df = pd.DataFrame(compliance_rows)
    st.dataframe(compliance_df, use_container_width=True, hide_index=True)
  else:
    st.info("No leader compliance data yet.")


def _render_manage_lists(db: Database) -> None:
  st.subheader("Manage areas and leaders")

  area_col, leader_col = st.columns(2)

  with area_col:
    st.markdown("#### Areas")
    with st.form("add_area_form"):
      new_area = st.text_input("New area name")
      if st.form_submit_button("Add area"):
        if new_area.strip():
          try:
            db.add_area(new_area)
            st.success(f"Added area: {new_area.strip()}")
            st.rerun()
          except Exception as exc:  # noqa: BLE001
            st.error(f"Could not add area: {exc}")
        else:
          st.warning("Enter an area name.")

    for area in db.list_areas():
      st.write(f"- {area.name}")

  with leader_col:
    st.markdown("#### Leaders")
    with st.form("add_leader_form"):
      new_leader = st.text_input("New leader name")
      if st.form_submit_button("Add leader"):
        if new_leader.strip():
          try:
            db.add_leader(new_leader)
            st.success(f"Added leader: {new_leader.strip()}")
            st.rerun()
          except Exception as exc:  # noqa: BLE001
            st.error(f"Could not add leader: {exc}")
        else:
          st.warning("Enter a leader name.")

    for leader in db.list_leaders():
      st.write(f"- {leader.name}")


def _current_week_progress(db: Database, config: GimbalWalkConfig) -> None:
  today = date.today()
  week_start = today - timedelta(days=today.weekday())
  week_end = week_start + timedelta(days=6)

  st.subheader("This week")
  leaders = db.list_leaders()
  if not leaders:
    return

  for leader in leaders:
    visits = db.list_visits(leader_id=leader.id, start_date=week_start, end_date=week_end)
    unique_areas = {visit.area_name for visit in visits}
    count = len(visits)
    status = _compliance_status(count, config.weekly_target.min, config.weekly_target.max)
    status_icon = {"Below target": "🔴", "On target": "🟢", "Above target": "🟡"}[status]
    st.markdown(
      f"{status_icon} **{leader.name}** — {count} visit(s) "
      f"({config.weekly_target.min}–{config.weekly_target.max} target) · **{status}**"
    )
    if unique_areas:
      st.caption("Areas visited: " + ", ".join(sorted(unique_areas)))


def run_app() -> None:
  st.set_page_config(
    page_title="Gimbal Walk Tracker",
    page_icon="🚶",
    layout="wide",
  )

  config = load_config()
  db = _init_state(config)

  st.title("Gimbal Walk Tracker")
  st.caption("Track floor leader visits, notes, and weekly compliance.")

  _current_week_progress(db, config)

  tab_log, tab_dashboard, tab_manage = st.tabs(["Log visit", "Dashboard", "Manage"])

  with tab_log:
    _render_log_visit(db, config)
    _render_recent_visits(db)

  with tab_dashboard:
    _render_dashboard(db, config)

  with tab_manage:
    _render_manage_lists(db)


if __name__ == "__main__":
  run_app()
