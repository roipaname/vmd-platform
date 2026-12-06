READER = {"X-API-Key": "dev-reader-key"}
STEWARD = {"X-API-Key": "dev-steward-key"}
VIN = "WBA5R1C00LFH12345"
BODY = {
    "brand": "BMW",
    "model_code": "G20",
    "fuel_type": "Benzin",  # legacy label: normalized by the same pipeline as IG_DOM
    "drive_type": "RWD",
    "displacement_cc": 1998,
    "production_plant": "ROS",
    "production_date": "15.03.2024",
    "market": "ZA",
    "color_code": "300",
}


async def create(client, vin=VIN, **overrides):
    return await client.put(f"/vehicles/{vin}", json=BODY | overrides, headers=STEWARD)


async def test_health(client):
    assert (await client.get("/health/live")).json() == {"status": "ok"}
    ready = await client.get("/health/ready")
    assert ready.status_code == 200 and ready.json()["database"] == "up"


async def test_auth_missing_key_and_insufficient_role(client):
    assert (await client.get(f"/vehicles/{VIN}")).status_code == 401
    r = await client.put(f"/vehicles/{VIN}", json=BODY, headers=READER)
    assert r.status_code == 403
    assert r.headers["content-type"] == "application/problem+json"


async def test_create_normalizes_and_returns_etag(client):
    r = await create(client)
    assert r.status_code == 201
    assert r.headers["ETag"] == '"1"' and r.headers["X-Upsert-Outcome"] == "CREATED"
    assert r.json()["fuel_type"] == "PETROL"  # "Benzin" was normalized
    assert r.json()["source_system"] == "MANUAL"

    got = await client.get(f"/vehicles/{VIN}", headers=READER)
    assert got.status_code == 200 and got.headers["ETag"] == '"1"'


async def test_update_requires_matching_if_match(client):
    await create(client)
    changed = BODY | {"color_code": "475"}

    missing = await client.put(f"/vehicles/{VIN}", json=changed, headers=STEWARD)
    assert missing.status_code == 428

    stale = await client.put(
        f"/vehicles/{VIN}", json=changed, headers=STEWARD | {"If-Match": '"7"'}
    )
    assert stale.status_code == 412
    assert stale.json()["details"]["current_etag"] == '"1"'

    ok = await client.put(f"/vehicles/{VIN}", json=changed, headers=STEWARD | {"If-Match": '"1"'})
    assert ok.status_code == 200 and ok.headers["ETag"] == '"2"'

    history = (await client.get(f"/vehicles/{VIN}/history", headers=READER)).json()
    assert [v["version"] for v in history] == [1, 2]
    audit = (await client.get(f"/vehicles/{VIN}/audit", headers=READER)).json()
    assert audit[-1]["before"] == {"color_code": "300"}
    assert audit[-1]["actor"] == "apikey:steward"


async def test_invalid_vehicle_returns_all_issues(client):
    r = await create(client, fuel_type="Elektro")  # BEV with 1998 cc
    assert r.status_code == 422
    codes = [i["code"] for i in r.json()["details"]["issues"]]
    assert codes == ["bev_has_displacement"]


async def test_not_found_echoes_correlation_id(client):
    r = await client.get(
        "/vehicles/WBA0000000000000X", headers=READER | {"X-Request-ID": "trace-me-123"}
    )
    assert r.status_code == 404
    assert r.headers["X-Request-ID"] == "trace-me-123"
    assert r.json()["correlation_id"] == "trace-me-123"


async def test_keyset_pagination(client):
    for vin in ["WBA5R1C00LFH12345", "WBY8P2104N7K45678"]:
        await create(client, vin=vin, brand="BMW")
    await create(client, vin="WMW21DH0XN2R98765", brand="MINI")

    page1 = (await client.get("/vehicles?limit=2", headers=READER)).json()
    assert len(page1["items"]) == 2 and page1["next_cursor"]
    page2 = (
        await client.get(f"/vehicles?limit=2&after={page1['next_cursor']}", headers=READER)
    ).json()
    assert len(page2["items"]) == 1 and page2["next_cursor"] is None
    all_vins = [v["vin"] for v in page1["items"] + page2["items"]]
    assert all_vins == sorted(all_vins) and len(set(all_vins)) == 3
