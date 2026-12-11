from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from io import BytesIO
from itertools import count
from unittest.mock import MagicMock
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy import select

from backend.database import SessionLocal, begin_write, now
from backend.main import app, expire
from backend.models import Audit, Donation, NgoVerification, PasswordReset, RecyclingRequest, User
from backend.security.auth import digest, hasher
from backend.services import recovery_mail
from backend.services.safety_policy import SAFETY_POLICY

HEADERS={"X-Food-Bridge":"1"}
PASSWORD="A long local test password"
CLIENTS = count(1)

@pytest.fixture(scope="module")
def running():
    with TestClient(app) as client:
        assert client.get("/api/v1/health").json() == {"status":"ok"}
        yield client

def visitor():
    return TestClient(app,headers=HEADERS,client=(f"192.0.2.{next(CLIENTS)}", 50000))

def account(role):
    client=visitor()
    email=f"{role}-{uuid4().hex[:10]}@example.test"
    response=client.post("/api/v1/auth/register",json={"name":role.title()+" Person","email":email,
        "password":PASSWORD,"role":role,"organization":"Local Kitchen" if role=="ngo" else "", "consent":True})
    assert response.status_code==201,response.text
    return client,response.json()["id"],email

def administrator():
    email=f"operator-{uuid4().hex[:8]}@example.test"
    with SessionLocal() as db:
        begin_write(db)
        db.add(User(name="Local Administrator",role="admin",email=email,password=hasher.hash(PASSWORD)))
        db.commit()
    client=visitor()
    assert client.post("/api/v1/auth/login",json={"email":email,"password":PASSWORD}).status_code==200
    return client

def verify(admin,client,id):
    image=BytesIO()
    Image.new("RGB",(40,40),"#b2cd92").save(image,format="PNG")
    resp=client.post("/api/v1/verification/document",files={"file":("registration.png",image.getvalue(),"image/png")})
    assert resp.status_code==200,resp.text
    doc=f"/api/v1/verification/{id}/document"
    assert visitor().get(doc).status_code==401
    assert admin.get(doc).status_code==200
    resp=admin.put(f"/api/v1/admin/verifications/{id}",json={"status":"Verified","notes":"Validated test document"})
    assert resp.status_code==200,resp.text

def payload(**overrides):
    current=datetime.now(UTC)
    values={"name":"Mysuru vegetable rice","description":"Sealed meal packs","category":"Cooked meals",
      "food_type":"Vegetarian","quantity":12.5,"unit":"kg","servings":30,
      "prepared_at":(current-timedelta(hours=1)).isoformat(),"expires_at":(current+timedelta(hours=3)).isoformat(),
      "pickup_start":(current-timedelta(minutes=5)).isoformat(),"pickup_end":(current+timedelta(hours=2)).isoformat(),
      "ingredients":"Rice, carrot, beans","allergens":"Shared kitchen","storage":"Covered",
      "packaging":"Food grade sealed boxes","city":"Mysuru","address":"12 Fictional Household Lane","lat":12.31594,
      "lng":76.65717,"contact":"Kitchen lead","phone":"9876543210","sealed":True,"protected_storage":True,
      "declaration":True,"accepted_safety_policy_version":SAFETY_POLICY["version"],"publish":True}
    return {**values,**overrides}

def create(client,**kwargs):
    response=client.post("/api/v1/donations",json=payload(**kwargs))
    assert response.status_code==201,response.text
    return response.json()

def action(client,path,body=None):
    response=client.post("/api/v1"+path,json={} if body is None else body)
    assert response.status_code in {200,201},response.text
    return response.json()

def test_security_refresh_and_recovery(running):
    c,_,email=account("donor")
    raw=c.cookies.get("fb_refresh")
    assert c.get("/api/v1/me").status_code==200
    assert running.post("/api/v1/auth/logout",json={}).status_code==403
    assert c.post("/api/v1/auth/logout",headers={"Origin":"http://different.example"},json={}).status_code==403
    assert c.post("/api/v1/auth/refresh",json={}).status_code==200
    assert c.cookies.get("fb_refresh")!=raw
    assert "httponly" in c.get("/api/v1/me").headers.get("set-cookie","").lower() or c.cookies.get("fb_access")
    assert c.post("/api/v1/auth/logout",json={}).status_code==200
    assert c.get("/api/v1/me").status_code==401
    with SessionLocal() as db:
        stored=db.scalar(select(User).where(User.email==email))
        assert stored.password!=PASSWORD and hasher.verify(stored.password,PASSWORD)


def test_email_recovery_reports_unavailable_without_mail_settings(running, monkeypatch):
    monkeypatch.delenv("FB_SMTP_HOST", raising=False)
    client, user_id, email = account("donor")
    assert client.get("/api/v1/public").json()["recovery_email_available"] is False
    invalid = client.post("/api/v1/auth/recovery", json={"email": "invalid-email"})
    assert invalid.status_code == 422 and invalid.json()["errors"][0]["field"] == "email"
    existing = client.post("/api/v1/auth/recovery", json={"email": email})
    missing = client.post("/api/v1/auth/recovery", json={"email": "missing@example.test"})
    assert existing.status_code == missing.status_code == 503
    assert existing.json() == missing.json()
    with SessionLocal() as db:
        assert db.scalar(select(PasswordReset.id).where(PasswordReset.user_id == user_id)) is None


def test_smtp_recovery_delivers_a_single_use_link(running, monkeypatch):
    settings = {"FB_SMTP_HOST": "smtp.gmail.com", "FB_SMTP_PORT": "587", "FB_SMTP_STARTTLS": "1",
                "FB_SMTP_FROM": "sender@example.test", "FB_SMTP_USER": "sender@example.test",
                "FB_SMTP_PASSWORD": "mock-app-password"}
    for key, value in settings.items():
        monkeypatch.setenv(key, value)
    smtp = MagicMock()
    smtp.return_value.__enter__.return_value = smtp_client = MagicMock()
    monkeypatch.setattr(recovery_mail.smtplib, "SMTP", smtp)

    client, user_id, email = account("donor")
    assert client.get("/api/v1/public").json()["recovery_email_available"] is True
    response = client.post("/api/v1/auth/recovery", json={"email": email})
    unknown = client.post("/api/v1/auth/recovery", json={"email": "missing@example.test"})
    assert response.status_code == unknown.status_code == 202 and response.json() == unknown.json()
    smtp.assert_called_once_with("smtp.gmail.com", 587, timeout=10)
    assert [call[0] for call in smtp_client.method_calls] == ["starttls", "login", "send_message"]
    smtp_client.login.assert_called_once_with("sender@example.test", "mock-app-password")
    message = smtp_client.send_message.call_args.args[0]
    assert message["To"] == email
    reset_prefix = "http://testserver/#/reset/"
    token = message.get_content().split(reset_prefix, 1)[1].split()[0]
    assert token not in response.text

    with SessionLocal() as db:
        record = db.scalar(select(PasswordReset).where(PasswordReset.user_id == user_id))
        assert record.digest == digest(token) and record.digest != token

    replacement = "A newly changed test password"
    action(client, "/auth/reset", {"token": token, "password": replacement})
    assert client.post("/api/v1/auth/reset", json={"token": token, "password": replacement}).status_code == 400
    assert client.get("/api/v1/me").status_code == 401
    assert client.post("/api/v1/auth/login", json={"email": email, "password": PASSWORD}).status_code == 401
    assert client.post("/api/v1/auth/login", json={"email": email, "password": replacement}).json()["id"] == user_id
    with SessionLocal() as db:
        stored = db.get(User, user_id)
        assert stored.password != replacement and hasher.verify(stored.password, replacement)
        assert db.scalar(select(Audit.id).where(Audit.actor_id == user_id, Audit.action == "login"))

def test_donor_safety_agreement_required_to_publish(running):
    donor, donor_id, _ = account("donor")
    policy = donor.get("/api/v1/donations/safety-policy").json()
    assert policy["terms"]
    listing = "/api/v1/donations"
    without_acceptance = payload()
    without_acceptance.pop("accepted_safety_policy_version")
    rejected = donor.post(listing, json=without_acceptance)
    assert rejected.status_code == 422 and "safety agreement" in rejected.json()["detail"]
    assert donor.post(listing, json=payload(accepted_safety_policy_version="older")).status_code == 422
    assert donor.get(listing).json()["items"] == []

    draft = create(donor, publish=False)
    path = f"{listing}/{draft['id']}"
    assert "safety_policy_acceptance" not in draft
    assert donor.put(path, json=without_acceptance).status_code == 422
    assert donor.get(path).json()["status"] == "DRAFT"

    published = donor.put(path, json=payload(accepted_safety_policy_version=policy["version"]))
    assert published.status_code == 200, published.text
    record = published.json()["safety_policy_acceptance"]
    assert record["accepted_by"] == donor_id and record["accepted_at"]
    assert record["version"] == policy["version"] and record["terms"] == policy["terms"]
    assert published.json()["status"] == "AVAILABLE"
    updated = donor.put(path, json={**without_acceptance, "name": "Updated food details", "publish": False})
    assert updated.status_code == 200 and updated.json()["safety_policy_acceptance"] == record

    duplicate = action(donor, f"/donations/{draft['id']}/repeat")
    copied = donor.get(f"{listing}/{duplicate['id']}").json()
    assert copied["status"] == "DRAFT" and "safety_policy_acceptance" not in copied

def test_full_workflow_concurrent_award_and_privacy(running):
    donor,_,_=account("donor")
    ngo,ngo_id,_=account("ngo")
    other,other_id,_=account("ngo")
    volunteer,volunteer_id,volunteer_email=account("volunteer")
    intruder,_,_=account("volunteer")
    admin=administrator()
    draft=create(donor,name="",publish=False)
    assert draft["status"]=="DRAFT"
    response=donor.put(f"/api/v1/donations/{draft['id']}",json=payload())
    assert response.status_code==200,response.text
    row=response.json(); id=row["id"]; path=f"/donations/{id}"
    preview=ngo.get("/api/v1"+path).json()
    assert "address" not in preview and "phone" not in preview and preview["lat"]==12.32
    assert ngo.post("/api/v1"+path+"/requests",json={}).status_code==403
    verify(admin,ngo,ngo_id)
    verify(admin,other,other_id)
    requests=[action(client,path+"/requests",{"message":"We can collect it."}) for client in (ngo,other)]
    assert ngo.post("/api/v1"+path+"/requests",json={}).status_code==409
    def accept(row):
        with visitor() as actor:
            actor.cookies.set("fb_access",donor.cookies.get("fb_access"))
            return actor.post(f"/api/v1{path}/requests/{row['id']}",json={"action":"accept"})
    with ThreadPoolExecutor() as pool:
        replies=list(pool.map(accept,requests))
    assert sorted(response.status_code for response in replies)==[200,409]
    if replies[1].status_code==200:
        ngo,other=other,ngo
    detail=ngo.get("/api/v1"+path).json()
    assert detail["address"]=="12 Fictional Household Lane"
    assert detail["phone"]=="9876543210" and detail["contact"]=="Kitchen lead"
    another=other.get("/api/v1"+path).json()
    assert "phone" not in another and "address" not in another
    assert "address" not in other.get("/api/v1"+path).json()
    task=action(ngo,"/volunteers/invite",{"email":volunteer_email})
    assert task["membership"]=="Invited"
    action(volunteer,f"/volunteers/{volunteer_id}/membership",{"action":"accept"})
    pickup={"pickup_at":(datetime.now(UTC)+timedelta(minutes=20)).isoformat()}
    assert ngo.post("/api/v1"+path+"/schedule",json=pickup).status_code==409
    signatures={"accept":True,"reference":detail["agreement"]["reference"]}
    action(ngo,path+"/agreement",signatures)
    action(donor,path+"/agreement",signatures)
    action(ngo,path+"/schedule",pickup)
    action(ngo,path+"/assignment",{"volunteer_id":volunteer_id})
    assert intruder.get("/api/v1"+path).status_code==404
    action(volunteer,path+"/assignment/response",{"action":"accept"})
    code=action(donor,path+"/otp")["code"]
    condition={"sealed":True,"suitable":True,"storage_ok":True,"quantity":12,"servings":29}
    wrong="000000" if code!="000000" else "000001"
    assert volunteer.post("/api/v1"+path+"/collect",json={**condition,"code":wrong}).status_code==400
    action(volunteer,path+"/collect",{**condition,"code":code})
    assert volunteer.post("/api/v1"+path+"/collect",json={**condition,"code":code}).status_code==409
    action(volunteer,path+"/deliver",{"message":"Delivered to receiver."})
    action(ngo,path+"/complete",condition)
    result=donor.get("/api/v1"+path).json()
    assert result["status"]=="COMPLETED" and result["received_quantity"]==12
    assert "PICKED_UP" in [entry["status"] for entry in result["timeline"]]
    stats=donor.get("/api/v1/analytics").json()
    assert (stats["completed"],stats["estimated_meals"],stats["kilograms"])==(1,29,12)
    target=result["review_targets"][0]["id"]
    action(donor,path+"/reviews",{"target_id":target,"stars":5,"comment":"Coordinated well."})
    assert donor.post("/api/v1"+path+"/reviews",json={"target_id":target,"stars":5}).status_code==409
    receipt=donor.get("/api/v1"+path+"/documents/receipt.txt")
    assert receipt.status_code==200 and "Confirmed servings: 29" in receipt.text
    assert other.get("/api/v1"+path+"/documents/agreement.txt").status_code==404
    unread=volunteer.get("/api/v1/notifications").json()["unread"]
    assert unread>0
    with volunteer.websocket_connect("/api/v1/notifications/live",headers={"Origin":"http://testserver"}) as ws:
        assert ws.receive_json()["unread"]==unread
    action(volunteer,"/notifications/read")
    assert volunteer.get("/api/v1/notifications").json()["unread"]==0

def test_expiry_release_and_organic_waste(running):
    donor,_,_=account("donor")
    ngo,ngo_id,_=account("ngo")
    with SessionLocal() as db:
        begin_write(db)
        db.scalar(select(NgoVerification).where(NgoVerification.ngo_id==ngo_id)).status="Verified"
        db.commit()
    item=create(donor)
    path=f"/donations/{item['id']}"
    request=action(ngo,path+"/requests")
    action(donor,path+f"/requests/{request['id']}",{"action":"accept"})
    action(ngo,path+f"/requests/{request['id']}",{"action":"cancel"})
    assert donor.get("/api/v1"+path).json()["status"]=="AVAILABLE"
    with SessionLocal() as db:
        begin_write(db)
        db.get(Donation,item["id"]).expires_at=now()-timedelta(seconds=1)
        db.commit()
    assert ngo.post("/api/v1"+path+"/requests",json={}).status_code==409
    expire()
    assert donor.get("/api/v1"+path).json()["status"]=="EXPIRED"
    assert item["id"] not in [row["id"] for row in ngo.get("/api/v1/donations?scope=discover").json()["items"]]
    admin=administrator()
    partner=action(admin,"/recyclers",{"name":"Community Compost","kind":"Composting","city":"Mysuru","contact":"compost@example.test"})
    waste=action(donor,"/recycling",{"recycler_id":partner["id"],"description":"Vegetable trimmings","kilograms":8})
    update_path=f"/recycling/{waste['id']}/status"
    scheduled=(datetime.now(UTC)+timedelta(hours=1)).isoformat()
    action(donor,update_path,{"status":"Scheduled","scheduled_at":scheduled})
    assert donor.post("/api/v1"+update_path,json={"status":"Collected"}).status_code==409
    action(donor,update_path,{"status":"Cancelled"})
    assert donor.get("/api/v1/analytics").json()["kilograms"]==0
    waste=action(donor,"/recycling",{"recycler_id":partner["id"],"description":"Composting trimmings","kilograms":6})
    update_path=f"/recycling/{waste['id']}/status"
    action(donor,update_path,{"status":"Scheduled","scheduled_at":scheduled})
    with SessionLocal() as db:
        begin_write(db)
        db.get(RecyclingRequest,waste["id"]).scheduled_at=now()-timedelta(seconds=5)
        db.commit()
    action(donor,update_path,{"status":"Collected"})
    metrics=donor.get("/api/v1/analytics").json()
    assert metrics["recycling_kg"]==6 and metrics["kilograms"]==0

def test_requirements_safety_and_backup(running):
    admin=administrator()
    donor,_,_=account("donor")
    ngo,ngo_id,_=account("ngo")
    verify(admin,ngo,ngo_id)
    deadline=(datetime.now(UTC)+timedelta(hours=2)).isoformat()
    need=action(ngo,"/requirements",{"title":"Community dinner","servings":30,"city":"Mysuru","deadline":deadline,"urgency":"Urgent"})
    assert need["id"] in [item["id"] for item in donor.get("/api/v1/requirements").json()]
    action(ngo,f"/requirements/{need['id']}/status",{"status":"Fulfilled"})
    assert need["id"] not in [item["id"] for item in donor.get("/api/v1/requirements").json()]
    food=create(donor)
    action(donor,f"/donations/{food['id']}/unsafe",{"reason":"Packaging was damaged."})
    report=next(row for row in admin.get("/api/v1/admin/safety").json() if row["donation_id"]==food["id"])
    assert admin.put(f"/api/v1/admin/cases/safety/{report['id']}",json={"status":"Resolved","resolution":"Confirmed disposal"}).status_code==200
    name=action(admin,"/admin/backups")["name"]
    assert admin.get("/api/v1/admin/backups/"+name).content.startswith(b"SQLite format 3")
    assert donor.get("/api/v1/admin/backups/"+name).status_code==403

def test_operator_password_recovery_revokes_previous_session(running):
    from backend.routers.auth import make_reset
    client, user_id, email = account("donor")
    with SessionLocal() as db:
        begin_write(db)
        link = make_reset(db, db.get(User, user_id))
        db.commit()
    token = link.rsplit("/", 1)[1]
    assert client.post("/api/v1/auth/reset", json={"token": token, "password": " a padded password "}).status_code == 422
    new_password = "A new tested password"
    action(client, "/auth/reset", {"token": token, "password": new_password})
    assert client.get("/api/v1/me").status_code == 401
    assert client.post("/api/v1/auth/reset", json={"token": token, "password": PASSWORD}).status_code == 400
    assert client.post("/api/v1/auth/login", json={"email": email, "password": new_password}).status_code == 200
