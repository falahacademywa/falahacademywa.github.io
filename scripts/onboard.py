# -*- coding: utf-8 -*-
"""Onboard new students (phase 53, President 2026-11-30): what used to be done by hand after Accept -> Enroll.

Run by the GitHub job "Onboard new students" (every 10 minutes, prod only), or by hand:
    python scripts/onboard.py              # SUPABASE_URL and SUPABASE_SERVICE_KEY from the environment
    python scripts/onboard.py --env dev    # on the President's PC: keys from %USERPROFILE%\\.falah\\supabase.env

For every queued `onboarding` row (made by accept_and_onboard):
  1. the parent's portal login: created with a random temporary password and "change at first sign-in",
     or the existing one reused (a sibling's parent); linked to the student as primary contact
  2. the welcome package (scripts/welcome_package.py) into the private bucket admission-packages
  3. onboarding_finish(): the office task and an alert to the full admins
Never e-mails anyone: the Gmail script only makes a DRAFT for the President to check and send.
Logs carry student numbers only (the job's log is public): no names, e-mails or passwords.
"""
import json, os, re, secrets, sys, tempfile, urllib.error, urllib.parse, urllib.request
import datetime as dt

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import welcome_package as wp  # noqa: E402

if "--env" in sys.argv:
    which = sys.argv[sys.argv.index("--env") + 1]
    env = dict(l.strip().split("=", 1) for l in open(os.path.expanduser("~/.falah/supabase.env"), encoding="utf-8") if "=" in l)
    URL = {"dev": "https://rlaqpzeqmmlrdeqfbjyq.supabase.co", "prod": "https://xettxhdspqcgmsitlahq.supabase.co"}[which]
    KEY = env["FALAH_SUPABASE_SERVICE_KEY_" + which.upper()].strip().strip('"')
else:
    URL, KEY = os.environ.get("SUPABASE_URL", "").rstrip("/"), os.environ.get("SUPABASE_SERVICE_KEY", "")
if not URL or not KEY:
    print("Supabase settings missing - nothing to do."); sys.exit(0)
H = {"apikey": KEY, "Authorization": "Bearer " + KEY}


def call(method, path, body=None, prefer=None, raw=None, ctype="application/json", extra=None):
    h = dict(H, **({"Content-Type": ctype} if (body is not None or raw is not None) else {}), **(extra or {}))
    if prefer: h["Prefer"] = prefer
    data = raw if raw is not None else (json.dumps(body).encode() if body is not None else None)
    r = urllib.request.Request(URL + path, data=data, headers=h, method=method)
    try:
        with urllib.request.urlopen(r, timeout=60) as x:
            t = x.read()
            return json.loads(t) if t and x.headers.get_content_type() == "application/json" else t
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"{method} {path.split('?')[0]} -> HTTP {e.code}: {e.read().decode(errors='replace')[:200]}") from None


rest = lambda method, p, body=None, prefer=None: call(method, "/rest/v1/" + p, body, prefer)
rpc = lambda fn, args=None: call("POST", f"/rest/v1/rpc/{fn}", args or {})


def one(p):
    rows = rest("GET", p)
    return rows[0] if rows else None


def temp_password():
    # easy to read and type: no 0/O, 1/l/I
    al = "ABCDEFGHJKMNPQRSTUVWXYZabcdefghjkmnpqrstuvwxyz23456789"
    pick = lambda n: "".join(secrets.choice(al) for _ in range(n))
    return f"Falah-{pick(4)}-{pick(4)}"


def slug(name):
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")


def parent_login(o, st, ap, father):
    """Returns (login, parent_id, temp password or None)."""
    email = (ap.get("parent_email") or "").strip().lower()
    if not email or "@" not in email:
        raise RuntimeError("the application has no parent e-mail, so no portal login can be made")
    name = (father or ap.get("parent_name") or "").strip() or email
    sec = one(f"onboarding_secrets?onboarding_id=eq.{o['id']}&select=temp_password")
    prof = one("profiles?email=eq." + urllib.parse.quote(email) + "&select=id,role")
    if prof and prof["role"] != "parent":
        raise RuntimeError("the parent's e-mail already belongs to a staff, teacher or admin login")
    if prof and not sec:
        login, pid, pw = "existing", prof["id"], None
    elif prof and sec:       # a retry: the login was made on an earlier attempt
        login, pid, pw = "created", prof["id"], sec["temp_password"]
    else:
        pw = temp_password()
        u = call("POST", "/auth/v1/admin/users", {"email": email, "password": pw, "email_confirm": True,
                                                   "user_metadata": {"full_name": name}})
        pid, login = u["id"], "created"
        rest("POST", "onboarding_secrets?on_conflict=onboarding_id", {"onboarding_id": o["id"], "temp_password": pw},
             prefer="resolution=merge-duplicates,return=minimal")
    if login == "created":
        patch = {"role": "parent", "full_name": name, "must_change_password": True}
        if ap.get("parent_phone"): patch["phone"] = ap["parent_phone"]
        rest("PATCH", f"profiles?id=eq.{pid}", patch, prefer="return=minimal")
    rest("POST", "parent_students?on_conflict=parent_id,student_id",
         {"parent_id": pid, "student_id": st["id"], "relationship": "father" if father else "parent", "is_primary_contact": True},
         prefer="resolution=ignore-duplicates,return=minimal")
    return login, pid, pw


def onboard(oid, assets):
    o = one(f"onboarding?id=eq.{oid}&select=*")
    st = one(f"students?id=eq.{o['student_id']}&select=id,student_no,first_name,last_name,gender,date_of_birth")
    tag = f"student {st['student_no']}"
    enr = one(f"enrollments?student_id=eq.{st['id']}&status=eq.active&select=id,grade_name,fee_plans(total_amount)")
    if not enr: raise RuntimeError("no active enrollment")
    grade = enr["grade_name"]
    if grade not in wp.GRADES:
        raise RuntimeError(f"no welcome package design for {grade} (only {', '.join(wp.GRADES)})")
    fp = enr.get("fee_plans")
    fee = float((fp[0] if isinstance(fp, list) and fp else fp or {}).get("total_amount") or 0)
    ap = one(f"applicants?student_id=eq.{st['id']}&select=parent_name,parent_email,parent_phone") or {}
    fa = one(f"guardians?student_id=eq.{st['id']}&relationship=eq.father&select=name") or {}
    father = (fa.get("name") or "").strip() or None

    login, pid, pw = parent_login(o, st, ap, father)
    print(f"{tag}: parent login {login}")

    S = wp.make_s(st["first_name"].strip(), st["last_name"].strip(), grade,
                  "F" if (st.get("gender") or "").lower().startswith("f") else "M", tuition=fee,
                  dob=st.get("date_of_birth"), parent=father or (ap.get("parent_name") or "").strip() or "Parent",
                  father=father, email=(ap.get("parent_email") or "").strip().lower(), temp_pw=pw or "",
                  start=o.get("first_day") or dt.date.today().isoformat())
    work = tempfile.mkdtemp(prefix="falah-onboard-")
    paths, merged = wp.build(S, os.path.join(work, "out"), os.path.join(work, "tmp"), login=(login == "created"), log=lambda m: None)

    files = []
    for p in [merged] + paths:
        name = os.path.basename(p)
        part = name.split(" - ", 1)[1] if " - " in name else name
        key = f"{st['id']}/{'00-print-all' if p == merged else slug(part[:-4])}.pdf"
        data = open(p, "rb").read()
        call("POST", "/storage/v1/object/admission-packages/" + key, raw=data, ctype="application/pdf", extra={"x-upsert": "true"})
        files.append({"name": name, "path": key, "bytes": len(data), "print": p == merged})
    r = rpc("onboarding_finish", {"p_id": oid, "p_files": files, "p_login": login, "p_parent": pid})
    print(f"{tag}: package uploaded ({len(files)} files), office task #{(r or {}).get('task')}")


def main():
    assets = tempfile.mkdtemp(prefix="falah-assets-")
    got_assets = False
    done = 0
    while done < 5:
        oid = rpc("onboarding_claim")
        if not oid: break
        done += 1
        try:
            if not got_assets:
                for f in wp.ASSET_FILES:
                    open(os.path.join(assets, f), "wb").write(call("GET", "/storage/v1/object/onboarding-assets/" + urllib.parse.quote(f)))
                wp.set_assets(assets); got_assets = True
            onboard(oid, assets)
        except Exception as e:  # noqa: BLE001  (the row is marked failed and the admins are told)
            msg = str(e) or e.__class__.__name__
            # the full message goes to the admins only (it may quote an e-mail); the public log gets the type
            print(f"onboarding {oid[:8]}: FAILED ({e.__class__.__name__}) - details saved for the admins")
            rpc("onboarding_fail", {"p_id": oid, "p_error": msg})
    print(f"onboarding: {done} handled" if done else "onboarding: nothing queued")


if __name__ == "__main__":
    main()
