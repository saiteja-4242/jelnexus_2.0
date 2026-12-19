
import streamlit as st
import pandas as pd
from datetime import datetime

st.set_page_config(
    page_title="JalNexus",
    page_icon="💧",
    layout="wide"
)

# Temporary session storage
if "reports" not in st.session_state:
    st.session_state.reports = []

if "sources" not in st.session_state:
    st.session_state.sources = [
        {
            "Name": "Demo Reservoir A",
            "Location": "Kukatpally",
            "Available Litres": 80000,
            "Max Supply Litres": 50000,
            "Quality Verified": True,
            "Distance KM": 5
        },
        {
            "Name": "Demo Tank B",
            "Location": "Miyapur",
            "Available Litres": 60000,
            "Max Supply Litres": 40000,
            "Quality Verified": True,
            "Distance KM": 8
        },
        {
            "Name": "Demo Source C",
            "Location": "Gachibowli",
            "Available Litres": 50000,
            "Max Supply Litres": 30000,
            "Quality Verified": False,
            "Distance KM": 3
        }
    ]

st.title("💧 JalNexus")
st.caption("Smart Water Shortage Support & Distribution System")

page = st.sidebar.radio(
    "Navigation",
    [
        "Home",
        "Citizen Portal",
        "Authority Dashboard",
        "Water Sources",
        "Nearby Source Finder"
    ]
)

# HOME
if page == "Home":
    st.header("Welcome to JalNexus")

    st.write(
        "Connecting available water resources "
        "to the people who need them most."
    )

    col1, col2, col3 = st.columns(3)

    with col1:
        st.metric("Water Sources", len(st.session_state.sources))

    with col2:
        st.metric("Shortage Reports", len(st.session_state.reports))

    with col3:
        st.metric(
            "Resolved Reports",
            sum(
                r["Status"] == "Resolved"
                for r in st.session_state.reports
            )
        )

    st.info("Our goal is to make every available drop count.")

# CITIZEN PORTAL
elif page == "Citizen Portal":
    st.header("📢 Citizen Water Complaint Portal")

    with st.form("citizen_report"):
        name = st.text_input("Your Name")
        mobile = st.text_input("Mobile Number")
        area = st.text_input("Village / Area Name")

        issue = st.selectbox(
            "Select Your Problem",
            [
                "Water Shortage",
                "No Water Supply",
                "Low Water Pressure",
                "Pipeline Leakage",
                "Water Quality Concern"
            ]
        )

        quantity = st.number_input(
            "Required Water (Litres)",
            min_value=0,
            step=100
        )

        description = st.text_area("Describe Your Problem")

        submitted = st.form_submit_button("Submit Report")

        if submitted:
            if not name.strip() or not area.strip():
                st.error("Please enter your name and area.")
            elif not mobile.isdigit() or len(mobile) != 10:
                st.error("Enter a valid 10-digit mobile number.")
            elif quantity <= 0:
                st.error("Required water must be greater than zero.")
            else:
                st.session_state.reports.append({
                    "Name": name,
                    "Mobile": mobile,
                    "Area": area.strip(),
                    "Issue": issue,
                    "Required Litres": quantity,
                    "Description": description,
                    "Status": "Pending",
                    "Time": datetime.now().strftime("%d-%m-%Y %H:%M")
                })

                st.success("Your report has been submitted successfully!")

# AUTHORITY DASHBOARD
elif page == "Authority Dashboard":
    st.header("🏢 Authority Dashboard")

    reports = st.session_state.reports

    if reports:
        df = pd.DataFrame(reports)

        col1, col2, col3 = st.columns(3)

        col1.metric("Total Reports", len(reports))
        col2.metric(
            "Pending",
            sum(r["Status"] == "Pending" for r in reports)
        )
        col3.metric(
            "Resolved",
            sum(r["Status"] == "Resolved" for r in reports)
        )

        st.subheader("Citizen Reports")
        st.dataframe(df, use_container_width=True, hide_index=True)

        st.subheader("Update Report Status")

        index = st.selectbox(
            "Select Report",
            range(len(reports)),
            format_func=lambda i:
                f"{reports[i]['Name']} - {reports[i]['Area']}"
        )

        status = st.selectbox(
            "New Status",
            ["Pending", "In Progress", "Resolved"]
        )

        if st.button("Update Status"):
            st.session_state.reports[index]["Status"] = status
            st.success("Report status updated!")
            st.rerun()

        st.subheader("Area-wise Reports")
        summary = df.groupby("Area").size()
        st.bar_chart(summary)

    else:
        st.info("No citizen reports received yet.")

# WATER SOURCES
elif page == "Water Sources":
    st.header("💧 Water Source Management")

    st.write("Add and monitor available water sources.")

    with st.form("source_form"):
        source_name = st.text_input("Source Name")
        location = st.text_input("Source Location")

        available = st.number_input(
            "Available Water (Litres)",
            min_value=0,
            step=1000
        )

        capacity = st.number_input(
            "Maximum Supply Capacity (Litres)",
            min_value=0,
            step=1000
        )

        distance = st.number_input(
            "Distance from target area (KM)",
            min_value=0.0,
            step=0.5
        )

        verified = st.checkbox("Water quality verified")

        add_source = st.form_submit_button("Add Water Source")

        if add_source:
            if not source_name.strip() or not location.strip():
                st.error("Enter source name and location.")
            elif available <= 0 or capacity <= 0:
                st.error("Enter valid water availability and capacity.")
            else:
                st.session_state.sources.append({
                    "Name": source_name,
                    "Location": location,
                    "Available Litres": available,
                    "Max Supply Litres": capacity,
                    "Quality Verified": verified,
                    "Distance KM": distance
                })

                st.success("Water source added successfully!")
                st.rerun()

    st.subheader("Available Water Sources")

    
st.subheader("Available Water Sources")

if st.session_state.sources:
    source_df = pd.DataFrame(st.session_state.sources)
    st.dataframe(
        source_df,
        use_container_width=True,
        hide_index=True
    )

    st.subheader("🗑️ Delete Water Source")

    source_index = st.selectbox(
        "Select source to delete",
        range(len(st.session_state.sources)),
        format_func=lambda i: (
            f"{st.session_state.sources[i]['Name']} - "
            f"{st.session_state.sources[i]['Location']}"
        ),
        key="delete_source_select"
    )

    if st.button("Delete Selected Source"):
        deleted_name = st.session_state.sources[source_index]["Name"]

        st.session_state.sources.pop(source_index)

        st.success(f"{deleted_name} deleted successfully!")
        st.rerun()
else:
    st.info("No water sources available.")
