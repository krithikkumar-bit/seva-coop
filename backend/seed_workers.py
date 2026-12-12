import os
import secrets
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import database, models
from routers.workers import make_gate_pass_code
from security import hash_password, is_strong_seed_password, verify_password

WORKERS_DATA = [
    # 1. Electrician + AC Technician
    {
        "name": "Rajesh Sharma",
        "phone": "9811001001",
        "email": "rajesh.sharma@sevacoop.in",
        "skills": "Electrician, AC Technician",
        "experience": 7.5,
        "rate": 350,
        "bio": "Certified Industrial & Home Electrician. Expert in wiring, circuit breakers, and inverter setup.",
        "address": "Sector 14, Urban Block A",
        "lat": 28.6139,
        "lng": 77.2090,
        "rating_sum": 94.0,
        "rating_count": 20,
        "jobs_done": 82,
        "id_proof": "COOP-VER-1001",
    },
    {
        "name": "Amit Joshi",
        "phone": "9811001002",
        "email": "amit.joshi@sevacoop.in",
        "skills": "Electrician",
        "experience": 5.0,
        "rate": 350,
        "bio": "Appliance installation, smart switches, MCB troubleshooting, and full home electrical safety audits.",
        "address": "Green Park Main, Block 3",
        "lat": 28.5589,
        "lng": 77.2028,
        "rating_sum": 68.6,
        "rating_count": 14,
        "jobs_done": 45,
        "id_proof": "COOP-VER-1002",
    },
    {
        "name": "Deepak Verma",
        "phone": "9811001003",
        "email": "deepak.verma@sevacoop.in",
        "skills": "Electrician, AC Technician",
        "experience": 6.0,
        "rate": 400,
        "bio": "Specialized in high-voltage panels, split/window AC installation, and diagnostic copper coil repairs.",
        "address": "Preet Vihar, Phase 2",
        "lat": 28.6358,
        "lng": 77.2965,
        "rating_sum": 115.2,
        "rating_count": 24,
        "jobs_done": 95,
        "id_proof": "COOP-VER-1003",
    },
    {
        "name": "Rahul Gupta",
        "phone": "9811001004",
        "email": "rahul.gupta@sevacoop.in",
        "skills": "Electrician",
        "experience": 3.5,
        "rate": 320,
        "bio": "Quick-response electrician for power tripping, emergency lighting, and fan/geyser fittings.",
        "address": "Lajpat Nagar IV",
        "lat": 28.5677,
        "lng": 77.2433,
        "rating_sum": 43.2,
        "rating_count": 9,
        "jobs_done": 28,
        "id_proof": "COOP-VER-1004",
    },

    # 2. AC Technician
    {
        "name": "Manoj Kumar",
        "phone": "9811001005",
        "email": "manoj.kumar@sevacoop.in",
        "skills": "AC Technician",
        "experience": 8.0,
        "rate": 600,
        "bio": "HVAC specialist with 8 years field experience. Gas refilling, jet pump deep servicing, and PCB repairs.",
        "address": "Mayur Vihar Phase 1",
        "lat": 28.6083,
        "lng": 77.2942,
        "rating_sum": 156.8,
        "rating_count": 32,
        "jobs_done": 120,
        "id_proof": "COOP-VER-1005",
    },
    {
        "name": "Rohit Negi",
        "phone": "9811001006",
        "email": "rohit.negi@sevacoop.in",
        "skills": "AC Technician",
        "experience": 4.5,
        "rate": 550,
        "bio": "Certified inverter AC technician. Expert in Daikin, Voltas, LG, and Blue Star cooling optimization.",
        "address": "Malviya Nagar, Shivalik",
        "lat": 28.5375,
        "lng": 77.2081,
        "rating_sum": 58.8,
        "rating_count": 12,
        "jobs_done": 38,
        "id_proof": "COOP-VER-1006",
    },

    # 3. Plumber
    {
        "name": "Mukesh Kumar",
        "phone": "9811001007",
        "email": "mukesh.kumar@sevacoop.in",
        "skills": "Plumber",
        "experience": 9.0,
        "rate": 350,
        "bio": "Master plumber with 9+ years experience. Concealed pipeline repairs, bathroom fittings, and motor pumps.",
        "address": "Karol Bagh, Block 5",
        "lat": 28.6514,
        "lng": 77.1907,
        "rating_sum": 182.4,
        "rating_count": 38,
        "jobs_done": 140,
        "id_proof": "COOP-VER-1007",
    },
    {
        "name": "Dinesh Yadav",
        "phone": "9811001008",
        "email": "dinesh.yadav@sevacoop.in",
        "skills": "Plumber",
        "experience": 5.5,
        "rate": 350,
        "bio": "Expert in RO water purifier setup, drainage unclogging, water tank sanitization, and diverter valves.",
        "address": "Janakpuri West",
        "lat": 28.6297,
        "lng": 77.0772,
        "rating_sum": 73.5,
        "rating_count": 15,
        "jobs_done": 52,
        "id_proof": "COOP-VER-1008",
    },
    {
        "name": "Jagdish Prasad",
        "phone": "9811001009",
        "email": "jagdish.prasad@sevacoop.in",
        "skills": "Plumber, Carpenter",
        "experience": 7.0,
        "rate": 380,
        "bio": "Dual-trade artisan: kitchen plumbing fixtures, vanity sink installation, and modular hardware joinery.",
        "address": "Dwarka Sector 10",
        "lat": 28.5823,
        "lng": 77.0500,
        "rating_sum": 105.6,
        "rating_count": 22,
        "jobs_done": 75,
        "id_proof": "COOP-VER-1009",
    },
    {
        "name": "Vinay Sharma",
        "phone": "9811001010",
        "email": "vinay.sharma@sevacoop.in",
        "skills": "Plumber",
        "experience": 4.0,
        "rate": 320,
        "bio": "Fast response leak detection, CPVC/GI pipe fitting, flush tank repair, and bathroom geyser installation.",
        "address": "Saket, J-Block",
        "lat": 28.5244,
        "lng": 77.2167,
        "rating_sum": 44.1,
        "rating_count": 9,
        "jobs_done": 31,
        "id_proof": "COOP-VER-1010",
    },

    # 4. Carpenter
    {
        "name": "Harish Mistry",
        "phone": "9811001011",
        "email": "harish.mistry@sevacoop.in",
        "skills": "Carpenter",
        "experience": 11.0,
        "rate": 450,
        "bio": "Master carpenter. Custom furniture crafting, door hinge realignment, modular wardrobe assembly, and locks.",
        "address": "Kirti Nagar Timber Market",
        "lat": 28.6538,
        "lng": 77.1402,
        "rating_sum": 215.6,
        "rating_count": 44,
        "jobs_done": 160,
        "id_proof": "COOP-VER-1011",
    },
    {
        "name": "Mohan Lal",
        "phone": "9811001012",
        "email": "mohan.lal@sevacoop.in",
        "skills": "Carpenter",
        "experience": 6.5,
        "rate": 400,
        "bio": "Door installation, wooden flooring repair, hydraulic hinges, sofa repair, and customized shelving.",
        "address": "Vasant Kunj Sector C",
        "lat": 28.5293,
        "lng": 77.1539,
        "rating_sum": 88.2,
        "rating_count": 18,
        "jobs_done": 64,
        "id_proof": "COOP-VER-1012",
    },
    {
        "name": "Kuldeep Singh",
        "phone": "9811001013",
        "email": "kuldeep.singh@sevacoop.in",
        "skills": "Carpenter",
        "experience": 4.5,
        "rate": 380,
        "bio": "IKEA / urban furniture assembly, wooden window repair, antique timber restoration, and door locks.",
        "address": "Pitampura, ND Block",
        "lat": 28.6990,
        "lng": 77.1384,
        "rating_sum": 53.9,
        "rating_count": 11,
        "jobs_done": 37,
        "id_proof": "COOP-VER-1013",
    },

    # 5. Painter
    {
        "name": "Sanjay Verma",
        "phone": "9811001014",
        "email": "sanjay.verma@sevacoop.in",
        "skills": "Painter",
        "experience": 8.0,
        "rate": 500,
        "bio": "Exterior and interior wall painting, waterproofing putty, wall texture design, and anti-dampness treatment.",
        "address": "Rohini Sector 7",
        "lat": 28.7118,
        "lng": 77.1186,
        "rating_sum": 147.0,
        "rating_count": 30,
        "jobs_done": 110,
        "id_proof": "COOP-VER-1014",
    },
    {
        "name": "Naresh Pal",
        "phone": "9811001015",
        "email": "naresh.pal@sevacoop.in",
        "skills": "Painter",
        "experience": 5.0,
        "rate": 480,
        "bio": "Royal luxury emulsion finishes, wood polish (Melamine / PU), stencil artwork, and ceiling repairs.",
        "address": "Laxmi Nagar, Metro Pillar 38",
        "lat": 28.6304,
        "lng": 77.2773,
        "rating_sum": 78.4,
        "rating_count": 16,
        "jobs_done": 58,
        "id_proof": "COOP-VER-1015",
    },
    {
        "name": "Vinod Kumar",
        "phone": "9811001016",
        "email": "vinod.kumar@sevacoop.in",
        "skills": "Painter",
        "experience": 6.0,
        "rate": 480,
        "bio": "Specialist in anti-fungal wall treatments, exterior weather-coat paint, and clean single-day repaint service.",
        "address": "Kalkaji, Pocket A",
        "lat": 28.5402,
        "lng": 77.2530,
        "rating_sum": 93.1,
        "rating_count": 19,
        "jobs_done": 67,
        "id_proof": "COOP-VER-1016",
    },

    # 6. Cleaning
    {
        "name": "Anita Sharma",
        "phone": "9811001017",
        "email": "anita.sharma@sevacoop.in",
        "skills": "Cleaning",
        "experience": 6.0,
        "rate": 450,
        "bio": "Hospital-grade facility deep cleaning, mechanized bathroom floor scrubbing, and kitchen degreasing.",
        "address": "Paschim Vihar, Block A2",
        "lat": 28.6679,
        "lng": 77.1009,
        "rating_sum": 127.4,
        "rating_count": 26,
        "jobs_done": 89,
        "id_proof": "COOP-VER-1017",
    },
    {
        "name": "Geeta Devi",
        "phone": "9811001018",
        "email": "geeta.devi@sevacoop.in",
        "skills": "Cleaning, Domestic Helper",
        "experience": 7.0,
        "rate": 400,
        "bio": "Full apartment deep sanitization, sofa & mattress shampooing, balcony wash, and daily kitchen maintenance.",
        "address": "Patparganj, I.P. Extension",
        "lat": 28.6292,
        "lng": 77.3075,
        "rating_sum": 102.9,
        "rating_count": 21,
        "jobs_done": 78,
        "id_proof": "COOP-VER-1018",
    },
    {
        "name": "Suresh Kumar",
        "phone": "9811001019",
        "email": "suresh.cleaner@sevacoop.in",
        "skills": "Cleaning",
        "experience": 4.0,
        "rate": 420,
        "bio": "Office & residential deep cleaning with eco-friendly chemical disinfectants and industrial vacuuming.",
        "address": "Munirka Village",
        "lat": 28.5562,
        "lng": 77.1734,
        "rating_sum": 49.0,
        "rating_count": 10,
        "jobs_done": 35,
        "id_proof": "COOP-VER-1019",
    },
    {
        "name": "Pooja Verma",
        "phone": "9811001020",
        "email": "pooja.verma@sevacoop.in",
        "skills": "Cleaning",
        "experience": 5.0,
        "rate": 450,
        "bio": "Post-renovation cleanup specialist, window glass panel washing, and bathroom acid-free tile descaling.",
        "address": "Hauz Khas, Enclave",
        "lat": 28.5494,
        "lng": 77.2001,
        "rating_sum": 73.5,
        "rating_count": 15,
        "jobs_done": 50,
        "id_proof": "COOP-VER-1020",
    },

    # 7. Driver
    {
        "name": "Gurpreet Singh",
        "phone": "9811001021",
        "email": "gurpreet.singh@sevacoop.in",
        "skills": "Driver",
        "experience": 12.0,
        "rate": 350,
        "bio": "Commercial license holder with 12+ years experience. Expert driver for manual & automatic luxury cars.",
        "address": "Tilak Nagar, Block 12",
        "lat": 28.6366,
        "lng": 77.0965,
        "rating_sum": 171.5,
        "rating_count": 35,
        "jobs_done": 130,
        "id_proof": "COOP-VER-1021",
    },
    {
        "name": "Anil Yadav",
        "phone": "9811001022",
        "email": "anil.yadav@sevacoop.in",
        "skills": "Driver",
        "experience": 7.0,
        "rate": 300,
        "bio": "Punctual city & outstation chauffeur. Verified police record, clean background, and highway expertise.",
        "address": "Noida Sector 18",
        "lat": 28.5708,
        "lng": 77.3271,
        "rating_sum": 98.0,
        "rating_count": 20,
        "jobs_done": 72,
        "id_proof": "COOP-VER-1022",
    },
    {
        "name": "Rakesh Verma",
        "phone": "9811001023",
        "email": "rakesh.driver@sevacoop.in",
        "skills": "Driver",
        "experience": 5.0,
        "rate": 300,
        "bio": "Hourly city driver, airport pickup/drop, late night safe driving, and EV / hybrid vehicle certified.",
        "address": "Gurugram DLF Phase 3",
        "lat": 28.4986,
        "lng": 77.0927,
        "rating_sum": 58.8,
        "rating_count": 12,
        "jobs_done": 41,
        "id_proof": "COOP-VER-1023",
    },

    # 8. Gardener
    {
        "name": "Ramu Ram",
        "phone": "9811001024",
        "email": "ramu.ram@sevacoop.in",
        "skills": "Gardener",
        "experience": 10.0,
        "rate": 300,
        "bio": "Horticultural expert. Lawn maintenance, organic manure fertilization, bonsai pruning, and plant care.",
        "address": "Lodhi Colony, Complex",
        "lat": 28.5862,
        "lng": 77.2215,
        "rating_sum": 137.2,
        "rating_count": 28,
        "jobs_done": 104,
        "id_proof": "COOP-VER-1024",
    },
    {
        "name": "Bharat Saini",
        "phone": "9811001025",
        "email": "bharat.saini@sevacoop.in",
        "skills": "Gardener",
        "experience": 6.0,
        "rate": 300,
        "bio": "Terrace garden setup, drip irrigation installation, seasonal flowerbeds, and insect pest control.",
        "address": "Chanakyapuri, Block C",
        "lat": 28.5983,
        "lng": 77.1895,
        "rating_sum": 78.4,
        "rating_count": 16,
        "jobs_done": 56,
        "id_proof": "COOP-VER-1025",
    },
    {
        "name": "Santosh Kumar",
        "phone": "9811001026",
        "email": "santosh.gardener@sevacoop.in",
        "skills": "Gardener",
        "experience": 4.0,
        "rate": 280,
        "bio": "Balcony pot makeover, soil conditioning, hedge trimming, and indoor air-purifying plant curation.",
        "address": "Greater Kailash 1",
        "lat": 28.5527,
        "lng": 77.2355,
        "rating_sum": 44.1,
        "rating_count": 9,
        "jobs_done": 32,
        "id_proof": "COOP-VER-1026",
    },

    # 9. Caregiver
    {
        "name": "Sunita Devi",
        "phone": "9811001027",
        "email": "sunita.devi@sevacoop.in",
        "skills": "Caregiver",
        "experience": 8.0,
        "rate": 550,
        "bio": "Certified geriatric healthcare attendant. Compassionate elderly care, medicine schedule, mobility assistance.",
        "address": "Vasant Vihar, Block E",
        "lat": 28.5603,
        "lng": 77.1611,
        "rating_sum": 161.7,
        "rating_count": 33,
        "jobs_done": 90,
        "id_proof": "COOP-VER-1027",
    },
    {
        "name": "Nirmala Rao",
        "phone": "9811001028",
        "email": "nirmala.rao@sevacoop.in",
        "skills": "Caregiver",
        "experience": 5.5,
        "rate": 550,
        "bio": "Post-operative patient recovery, vitals tracking (BP/Sugar/O2), gentle physiotherapy, and meal assistance.",
        "address": "Defence Colony, C-Block",
        "lat": 28.5733,
        "lng": 77.2312,
        "rating_sum": 88.2,
        "rating_count": 18,
        "jobs_done": 52,
        "id_proof": "COOP-VER-1028",
    },
    {
        "name": "Lakshmi Bai",
        "phone": "9811001029",
        "email": "lakshmi.care@sevacoop.in",
        "skills": "Caregiver",
        "experience": 6.5,
        "rate": 500,
        "bio": "Certified palliative & elderly care assistant. Experienced in nighttime monitoring and emotional companionship.",
        "address": "South Extension Part 2",
        "lat": 28.5672,
        "lng": 77.2205,
        "rating_sum": 102.9,
        "rating_count": 21,
        "jobs_done": 68,
        "id_proof": "COOP-VER-1029",
    },

    # 10. Domestic Helper
    {
        "name": "Rekha Bai",
        "phone": "9811001030",
        "email": "rekha.bai@sevacoop.in",
        "skills": "Domestic Helper",
        "experience": 9.0,
        "rate": 280,
        "bio": "Experienced home cook and daily household support: North/South Indian cuisine, dish cleaning, and laundry.",
        "address": "CR Park, Market 2",
        "lat": 28.5369,
        "lng": 77.2519,
        "rating_sum": 142.1,
        "rating_count": 29,
        "jobs_done": 115,
        "id_proof": "COOP-VER-1030",
    },
    {
        "name": "Manju Devi",
        "phone": "9811001031",
        "email": "manju.devi@sevacoop.in",
        "skills": "Domestic Helper",
        "experience": 5.0,
        "rate": 280,
        "bio": "Healthy family meal preparation, kitchen hygiene, grocery sorting, and daily home organization.",
        "address": "Sarita Vihar, Pocket H",
        "lat": 28.5284,
        "lng": 77.2995,
        "rating_sum": 68.6,
        "rating_count": 14,
        "jobs_done": 48,
        "id_proof": "COOP-VER-1031",
    },
    {
        "name": "Parvati Shrestha",
        "phone": "9811001032",
        "email": "parvati.helper@sevacoop.in",
        "skills": "Domestic Helper",
        "experience": 6.0,
        "rate": 300,
        "bio": "Full-day household helper: child care support, home tidying, dusting, ironing, and wholesome cooking.",
        "address": "New Friends Colony",
        "lat": 28.5623,
        "lng": 77.2687,
        "rating_sum": 93.1,
        "rating_count": 19,
        "jobs_done": 62,
        "id_proof": "COOP-VER-1032",
    },
]

def seed_workers():
    db = database.SessionLocal()
    try:
        raw_demo_pw = os.getenv("DEMO_WORKER_PASSWORD", "").strip()
        valid_demo_pw = None
        if raw_demo_pw:
            if not is_strong_seed_password(raw_demo_pw):
                print(
                    "WARNING: DEMO_WORKER_PASSWORD is too weak (require >= 12 chars with letters & digits) - existing demo worker passwords preserved."
                )
            else:
                valid_demo_pw = raw_demo_pw

        societies = db.query(models.CooperativeSociety).order_by(models.CooperativeSociety.id.asc()).all()
        zones = ["Central", "North", "South", "East", "West"]

        emails = [w["email"].lower() for w in WORKERS_DATA]
        phones = [w["phone"] for w in WORKERS_DATA]
        existing_users = db.query(models.User).filter(
            (models.User.email.in_(emails)) | (models.User.phone.in_(phones))
        ).all()
        by_email = {u.email.lower(): u for u in existing_users if u.email}
        by_phone = {u.phone: u for u in existing_users if u.phone}

        uids = [u.id for u in existing_users]
        profiles_by_uid = (
            {p.user_id: p for p in db.query(models.WorkerProfile).filter(models.WorkerProfile.user_id.in_(uids)).all()}
            if uids
            else {}
        )
        welfare_uids = (
            {r[0] for r in db.query(models.WelfareRecord.worker_id).filter(models.WelfareRecord.worker_id.in_(uids)).all()}
            if uids
            else set()
        )

        # Fast-path guard for Vercel cold starts when all 32 demo workers & metadata are already synced
        first_u = by_email.get(WORKERS_DATA[0]["email"].lower())
        last_u = by_email.get(WORKERS_DATA[-1]["email"].lower())
        if (
            first_u
            and last_u
            and len(profiles_by_uid) >= len(WORKERS_DATA)
            and len(welfare_uids) >= len(WORKERS_DATA)
            and profiles_by_uid.get(first_u.id)
            and profiles_by_uid[first_u.id].society_id is not None
            and profiles_by_uid[first_u.id].gate_pass_code
            and profiles_by_uid.get(last_u.id)
            and profiles_by_uid[last_u.id].society_id is not None
            and profiles_by_uid[last_u.id].gate_pass_code
        ):
            if not valid_demo_pw or (
                verify_password(valid_demo_pw, first_u.password_hash)
                and verify_password(valid_demo_pw, last_u.password_hash)
            ):
                return

        created_count = 0
        synced_pw_count = 0
        for idx, w in enumerate(WORKERS_DATA):
            existing_user = by_email.get(w["email"].lower()) or by_phone.get(w["phone"])

            if not existing_user:
                pw_plain = valid_demo_pw or secrets.token_urlsafe(24)
                user = models.User(
                    full_name=w["name"],
                    phone=w["phone"],
                    email=w["email"].lower(),
                    password_hash=hash_password(pw_plain, rounds=10),
                    role="worker",
                    language="en",
                )
                db.add(user)
                db.flush()
                synced_pw_count += 1
            else:
                user = existing_user
                if valid_demo_pw and user.role == "worker" and not verify_password(valid_demo_pw, user.password_hash):
                    user.password_hash = hash_password(valid_demo_pw, rounds=10)
                    synced_pw_count += 1

            soc_id = societies[idx % len(societies)].id if societies else None
            zone = zones[idx % len(zones)]
            exp = w["experience"]
            skill_level = "Master" if exp >= 7 else ("Certified" if exp >= 3 else "Apprentice")

            profile = profiles_by_uid.get(user.id)
            if not profile:
                profile = models.WorkerProfile(
                    user_id=user.id,
                    society_id=soc_id,
                    skills=w["skills"],
                    skill_level=skill_level,
                    experience_years=w["experience"],
                    hourly_rate=w["rate"],
                    bio=w["bio"],
                    address=w["address"],
                    zone=zone,
                    lat=w["lat"],
                    lng=w["lng"],
                    availability="available",
                    verification_status="verified",
                    gate_pass_code=make_gate_pass_code(user.id),
                    id_proof_no=w["id_proof"],
                    rating_sum=w["rating_sum"],
                    rating_count=w["rating_count"],
                    jobs_done=w["jobs_done"],
                )
                db.add(profile)
                created_count += 1
            else:
                profile.verification_status = "verified"
                profile.skills = w["skills"]
                profile.availability = "available"
                if not profile.society_id and soc_id:
                    profile.society_id = soc_id
                if not profile.skill_level:
                    profile.skill_level = skill_level
                if not profile.zone:
                    profile.zone = zone
                if not profile.gate_pass_code:
                    profile.gate_pass_code = make_gate_pass_code(user.id)

            if user.id not in welfare_uids:
                db.add(models.WelfareRecord(
                    worker_id=user.id,
                    eshram_id=f"ES-100{user.id:04d}",
                    insurance_policy_no=f"COOP-INS-{user.id:05d}",
                    insurance_status="active",
                    welfare_balance=round((w["jobs_done"] or 1) * 18.5, 2),
                ))

        db.commit()
        if created_count or synced_pw_count:
            print(
                f"Demo workers synced ({len(WORKERS_DATA)} total, created={created_count}, passwords_synced={synced_pw_count})."
            )
    finally:
        db.close()

if __name__ == "__main__":
    seed_workers()
