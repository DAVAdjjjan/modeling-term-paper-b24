from petri.calendar import HeapCalendar, ScanCalendar
from qnet import Simulation
from study.conveyor import ConveyorParameters, Policy, build_conveyor


def test_heap_and_scan_calendars_give_identical_trajectories():
    network = build_conveyor(ConveyorParameters(policy=Policy.WAIT_AT_LAST))
    heap = Simulation(network, seed=5, calendar="heap").run(until=500)
    scan = Simulation(network, seed=5, calendar="scan").run(until=500)
    assert heap == scan


def test_events_with_equal_time_follow_scheduling_order():
    for calendar in (HeapCalendar(), ScanCalendar()):
        order = []
        for label in ("a", "b", "c"):
            calendar.schedule(1.0, lambda label=label, order=order: order.append(label))
        calendar.schedule(0.5, lambda order=order: order.append("early"))
        assert calendar.pop_due(0.4) is None
        while (event := calendar.pop_due(1.0)) is not None:
            event.action()
        assert order == ["early", "a", "b", "c"]
