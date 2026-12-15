import streamlit as st

MA = "https://www.militaryarchives.ie/"
CONTEXT = {
    "Black and Tans": (
        "1920–1921",
        "British ex-servicemen recruited to reinforce the Royal Irish Constabulary (RIC) during the War of Independence.",
        "Bureau of Military History",
        "https://www.militaryarchives.ie/en/online-collections/bureau-of-military-history-1913-1921",
    ),
    "Truce": (
        "July 11, 1921",
        "Ceasefire suspending Crown–IRA hostilities in the War of Independence ahead of London Treaty talks.",
        "Truce Liaison and Evacuation Papers",
        MA,
    ),
    "Civil War": (
        "1922–1923",
        "Conflict between Free State forces and anti-Treaty Republicans after the Anglo-Irish Treaty, including 77 official executions.",
        "Civil War Operations and Intelligence Reports",
        MA,
    ),
    "internment": (
        "1922–1925",
        "Anti-Treaty Republicans detained in internment camps, prisons, and barracks.",
        "Civil War Internment Collection",
        MA,
    ),
    "1916": (
        "Easter 1916",
        "Easter Rising centered in Dublin; Galway Irish Volunteers mobilized around Athenry and Moyode Castle under Liam Mellows.",
        "Military Service Pensions Collection",
        MA,
    ),
    "pension": (
        "1920s–1950s",
        "Veterans and dependents submitted sworn service and pension applications documenting local IRA rolls and actions.",
        "Military Service Pensions Collection",
        MA,
    ),
    "Athenry": (
        "Easter 1916",
        "Key assembly point for Galway Irish Volunteers during Easter Week before marches across East Galway.",
        "Bureau of Military History",
        MA,
    ),
    "Mountbellew": (
        "1916–1922",
        "1st (Mountbellew) Battalion, 3rd (South Roscommon) Brigade (MA/MSPC/RO/265); site of pub disarmament and night barracks raids.",
        "Military Service Pensions Collection (RO/265)",
        "http://mspcsearch.militaryarchives.ie/docs/files//PDF_Membership/8/RO%2060%20-%20611/MA-MSPC-RO-265.pdf",
    ),
        "cattle drive": (
        "April 1916",
        "Local land agitation and cattle drives around Moylough and Kilkerrin during Easter 1916, seeking division of grazing land among local smallholders.",
        "Galway Decade of Commemoration — Moylough Cattle Drive of 1916",
        "https://www.galwaydecadeofcommemoration.org/content/places/the-moylough-cattle-drive-of-1916",
    ),
"Moylough": (
        "1916–1923",
        "Parish and crossroads near Annaghmore; site of IRA road activity and the Moylough graveyard ambush.",
        "Brigade Activity Reports — Activity in Moylough",
        "https://www.militaryarchives.ie/en/online-collections/military-service-pensions-collection-1916-1923/brigade-activity-reports/operations/activity-in-moylough-galway",
    ),
    "Ballygar": (
        "1920–1922",
        "HQ of the 2nd (Ballygar) Battalion, 3rd (South Roscommon) Brigade (MA/MSPC/RO/267); site of the brigade convention.",
        "Military Service Pensions Collection (RO/267)",
        "http://mspcsearch.militaryarchives.ie/docs/files/PDF_Membership/8/MA-MSPC-RO-267.pdf",
    ),
    "Tuam": (
        "1920–1923",
        "Sacked by Black and Tans on July 20, 1920; later HQ of 4th (Tuam) Brigade (RO/273) and site of April 1923 executions.",
        "Military Service Pensions Collection (RO/273)",
        "http://mspcsearch.militaryarchives.ie/docs/files//PDF_Membership/8/RO%2060%20-%20611/MA-MSPC-RO-273.pdf",
    ),
    "Higgins": (
        "19th–20th c.",
        "Margaret Higgins of Coolkeen, Kilkerrin was Pat Mannion's mother; Thomas Higgins of Moylough appears in MSPC records.",
        "Military Service Pensions Collection (DP4409)",
        "https://www.militaryarchives.ie/uploads/documents/R20-release-names.pdf",
    ),
    "evict": (
        "1850s–1880s",
        "Post-Famine and Land War evictions—often using battering rams—across rural County Galway townlands.",
        "Maps, Plans & Drawings / Land Records",
        "https://www.askaboutireland.ie/griffith-valuation/",
    ),
    "Volunteers": (
        "1913–1922",
        "Irish Volunteers formed in 1913, later fighting as Óglaigh na hÉireann / IRA during 1919–1921.",
        "The Irish Volunteer & MSPC",
        MA,
    ),
}


def find_context(text: str):
    t = (text or "").lower()
    return [(k, *v) for k, v in CONTEXT.items() if k.lower() in t]


def render_context(text: str):
    matches = find_context(text)
    for k, when, blurb, coll, url in matches:
        st.markdown(
            f"<div class='context-banner'><b>{k}</b> &middot; <i>{when}</i><br>{blurb}<br>"
            f"<a class='ext-link-btn' href='{url}' target='_blank'>Archival Source: {coll} &#8599;</a></div>",
            unsafe_allow_html=True,
        )
    return len(matches)
