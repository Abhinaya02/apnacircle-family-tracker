from app.services.geofence import Place, detect_events, haversine_m

HOME = Place(id=1, name="Home", lat=21.1458, lon=79.0882, radius_m=100)


def test_haversine_zero_distance():
    assert haversine_m(21.1458, 79.0882, 21.1458, 79.0882) == 0


def test_haversine_about_111m_per_0_001_degree_lat():
    d = haversine_m(21.1458, 79.0882, 21.1468, 79.0882)
    assert 105 < d < 117


def test_arrive_when_entering_radius():
    inside, events = detect_events(set(), 21.1458, 79.0882, [HOME])
    assert inside == {1}
    assert [e.kind for e in events] == ["arrived"]


def test_no_event_when_far_away_and_outside():
    inside, events = detect_events(set(), 21.2000, 79.0882, [HOME])
    assert inside == set()
    assert events == []


def test_no_repeat_arrival_while_inside():
    inside, events = detect_events({1}, 21.1458, 79.0882, [HOME])
    assert inside == {1}
    assert events == []


def test_hysteresis_no_leave_just_outside_radius():
    # about 110 m away: outside 100 m radius, inside 120 m exit limit
    inside, events = detect_events({1}, 21.1468, 79.0882, [HOME])
    assert inside == {1}
    assert events == []


def test_leave_when_well_outside():
    inside, events = detect_events({1}, 21.1500, 79.0882, [HOME])
    assert inside == set()
    assert [e.kind for e in events] == ["left"]