import streamlit as st

PEOPLE = {
    "thomas_gavin": {
        "name": "Thomas Mannion (d. 1829) & Bridget Gavin (d. 1823)",
        "gen": "Earliest Inscribed Ancestors",
        "years": "c. 1766–1829",
        "note": "Earliest ancestors named on the old Ahascragh headstone ('erected by his son, Martin Mannion, for him and posterity').",
    },
    "thomas_kilgannon": {
        "name": "Thomas Mannion & Bridget Kilgannon",
        "gen": "Grandparents",
        "years": "19th c.",
        "note": "Farmed in Annaghmore East (Moylough) prior to battering-ram evictions and purchased land in Annaghmore West for £80 in gold.",
    },
    "william_margaret": {
        "name": "William Mannion & Margaret Higgins",
        "gen": "Parents",
        "years": "m. late 19th c.",
        "note": "William was an infant in a rocking cradle during an eviction in Annaghmore East; Margaret was from Coolkeen, Kilkerrin.",
    },
    "pat_1893": {
        "name": "Pat Mannion (Narrator)",
        "gen": "Narrator (b. 1893)",
        "years": "1893–c. 1980s",
        "note": "Recorded Jan 1, 1982 in Annaghmore West, Moylough (age 88); Irish Volunteer / anti-Treaty Republican, singer & folklore reciter.",
    },
    "delia": {
        "name": "Delia Mannion (Mrs. McMenamin)",
        "gen": "Sibling (Emigrated 1908)",
        "years": "em. 1908",
        "note": "Oldest sister; emigrated to America in 1908 (passage £8), living in New York and Philadelphia.",
    },
    "martin": {
        "name": "Martin Mannion",
        "gen": "Sibling (Emigrated 1910)",
        "years": "em. 1910",
        "note": "Brother who emigrated to America in 1910 (New York and Philadelphia).",
    },
    "brian": {
        "name": "Brian Mannion",
        "gen": "Sibling (Emigrated 1912)",
        "years": "em. 1912",
        "note": "Brother who emigrated to Philadelphia in 1912 and married a woman from Moycullen.",
    },
    "john": {
        "name": "John Mannion",
        "gen": "Sibling (Dewsbury & Moylough)",
        "years": "19th/20th c.",
        "note": "Worked at the Dewsbury ironworks/forge in England and later ran a public house in Moylough.",
    },
    "mary_reilly": {
        "name": "Mary Mannion (Mrs. John Reilly)",
        "gen": "Sibling (Moylough / East Galway)",
        "years": "20th c.",
        "note": "Married John Reilly and remained in Ireland; sister Margaret married brother Pat Reilly.",
    },
    "paul_greg": {
        "name": "Paul & Gregory Mannion",
        "gen": "1982 Recording Circle",
        "years": "rec. Jan 1, 1982",
        "note": "Nephews present at the New Year's Day 1982 recording in Annaghmore West; Gregory performed on Uilleann pipes.",
    },
}


def _node_box(key: str, highlight: bool = False) -> str:
    p = PEOPLE[key]
    short_title = p["name"].split("(")[0].strip()
    border = "#169B62" if highlight else "#C59B27"
    bg = "#ECFDF5" if highlight else "#FFFFFF"
    return (
        f'<div style="background:{bg};border:1.5px solid {border};border-radius:10px;'
        f'padding:9px 12px;min-width:190px;max-width:250px;box-shadow:0 2px 6px rgba(0,0,0,0.05);">'
        f'<div style="font-size:11px;font-weight:700;color:#154734;text-transform:uppercase;">{p["gen"]}</div>'
        f'<div style="font-family:Georgia,serif;font-weight:700;font-size:13.5px;color:#113829;">{short_title}</div>'
        f'<div style="font-size:11.5px;color:#475569;">{p["years"]}</div>'
        f'</div>'
    )


def render_family_tree(key_prefix: str = "default"):
    """Render a clean, self-contained HTML/CSS Mannion genealogy tree & interactive profile viewer."""
    branch_filter = st.selectbox(
        "Filter Genealogy View:",
        ["Full Recorded Lineage", "Direct Ancestral Line", "Siblings & Emigration", "1982 Recording Session"],
        key=f"{key_prefix}_ft_branch_filter",
    )

    if branch_filter == "Direct Ancestral Line":
        tree_html = (
            '<div style="display:flex;flex-direction:column;align-items:center;gap:10px;padding:12px 4px;">'
            + _node_box("thomas_gavin")
            + '<div style="font-size:12px;color:#64748B;">↓</div>'
            + _node_box("thomas_kilgannon")
            + '<div style="font-size:12px;color:#64748B;">↓</div>'
            + _node_box("william_margaret")
            + '<div style="font-size:12px;color:#64748B;">↓</div>'
            + _node_box("pat_1893", highlight=True)
            + "</div>"
        )
        visible_keys = ["thomas_gavin", "thomas_kilgannon", "william_margaret", "pat_1893"]
    elif branch_filter == "Siblings & Emigration":
        sibs_row = (
            '<div style="display:flex;flex-wrap:wrap;justify-content:center;gap:10px;">'
            + _node_box("pat_1893", highlight=True)
            + _node_box("delia")
            + _node_box("martin")
            + _node_box("brian")
            + _node_box("john")
            + _node_box("mary_reilly")
            + "</div>"
        )
        tree_html = (
            '<div style="display:flex;flex-direction:column;align-items:center;gap:10px;padding:12px 4px;">'
            + _node_box("william_margaret")
            + '<div style="font-size:12px;color:#64748B;">↓ Children of William Mannion &amp; Margaret Higgins</div>'
            + sibs_row
            + "</div>"
        )
        visible_keys = ["william_margaret", "pat_1893", "delia", "martin", "brian", "john", "mary_reilly"]
    elif branch_filter == "1982 Recording Session":
        tree_html = (
            '<div style="display:flex;flex-wrap:wrap;justify-content:center;gap:12px;padding:12px 4px;">'
            + _node_box("pat_1893", highlight=True)
            + _node_box("paul_greg")
            + "</div>"
        )
        visible_keys = ["pat_1893", "paul_greg"]
    else:
        sibs_row = (
            '<div style="display:flex;flex-wrap:wrap;justify-content:center;gap:8px;">'
            + _node_box("pat_1893", highlight=True)
            + _node_box("delia")
            + _node_box("martin")
            + _node_box("brian")
            + _node_box("john")
            + _node_box("mary_reilly")
            + "</div>"
        )
        tree_html = (
            '<div style="display:flex;flex-direction:column;align-items:center;gap:8px;padding:12px 4px;">'
            + _node_box("thomas_gavin")
            + '<div style="font-size:12px;color:#64748B;">↓</div>'
            + _node_box("thomas_kilgannon")
            + '<div style="font-size:12px;color:#64748B;">↓</div>'
            + _node_box("william_margaret")
            + '<div style="font-size:12px;color:#64748B;">↓</div>'
            + sibs_row
            + '<div style="font-size:12px;color:#64748B;">↓ Recorded Jan 1, 1982 with</div>'
            + _node_box("paul_greg")
            + "</div>"
        )
        visible_keys = list(PEOPLE.keys())

    st.markdown(tree_html, unsafe_allow_html=True)

    sel = st.selectbox(
        "Select Family Member / Line for Notes:",
        visible_keys,
        format_func=lambda k: PEOPLE[k]["name"],
        key=f"{key_prefix}_ft_person_select",
    )
    st.info(f"**{PEOPLE[sel]['name']}** ({PEOPLE[sel]['years']}) — {PEOPLE[sel]['note']}")
