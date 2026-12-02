"""Мережа Петрі та Петрі-об'єктна модель на прикладах, розрахованих вручну."""

import pytest

from petri import Arc, PetriObject, PetriObjectModel, Place, Transition
from petri.distributions import Constant

IMMEDIATE = Constant(0.0)


def generator(name: str, interval: float, output: Place) -> PetriObject:
    ready = Place(f"{name}.P", 1)
    arrival = Transition(
        "надходження",
        Constant(interval),
        inputs=[Arc(ready)],
        outputs=[Arc(ready), Arc(output)],
    )
    return PetriObject(name, [ready, output], [arrival])


def test_multichannel_transition_holds_several_tokens():
    source = Place("джерело", 3)
    done = Place("готово")
    work = Transition(
        "обробка", Constant(2.0), inputs=[Arc(source)], outputs=[Arc(done)]
    )
    model = PetriObjectModel([PetriObject("o", [source, done], [work])])
    model.advance(1.0)
    assert work.busy_channels.value == 3
    model.advance(2.0)
    assert done.tokens == 3
    assert work.busy_channels.mean(2.0) == pytest.approx(3.0)


def test_identified_place_connects_petri_objects():
    """Вихід генератора — це вхід другого об'єкта: обидва бачать ту саму позицію."""
    link = Place("зв'язок")
    out = Place("вихід")
    passing = Transition("передача", IMMEDIATE, inputs=[Arc(link)], outputs=[Arc(out)])
    model = PetriObjectModel(
        [generator("G", 1.0, link), PetriObject("R", [link, out], [passing])]
    )
    model.advance(5.5)
    assert out.tokens == 5
    assert link.tokens == 0


def test_conflict_is_resolved_by_priority():
    link = Place("вхід")
    low, high = Place("низький"), Place("високий")
    transitions = [
        Transition("t0", IMMEDIATE, inputs=[Arc(link)], outputs=[Arc(low)]),
        Transition(
            "t1",
            IMMEDIATE,
            inputs=[Arc(link)],
            outputs=[Arc(high)],
            priority=1,
        ),
    ]
    model = PetriObjectModel(
        [generator("G", 1.0, link), PetriObject("R", [link, low, high], transitions)]
    )
    model.advance(10.5)
    assert (high.tokens, low.tokens) == (10, 0)


def test_conflict_with_equal_priority_uses_probabilities():
    link = Place("вхід")
    a, b = Place("a"), Place("b")
    transitions = [
        Transition(
            "ta",
            IMMEDIATE,
            inputs=[Arc(link)],
            outputs=[Arc(a)],
            probability=0.2,
        ),
        Transition(
            "tb",
            IMMEDIATE,
            inputs=[Arc(link)],
            outputs=[Arc(b)],
            probability=0.8,
        ),
    ]
    model = PetriObjectModel(
        [generator("G", 1.0, link), PetriObject("R", [link, a, b], transitions)],
        seed=4,
    )
    model.advance(5000.5)
    assert a.tokens / 5000 == pytest.approx(0.2, abs=0.02)


def test_arc_weights_define_batches():
    parts, kits, boxes = Place("деталі", 7), Place("комплекти", 0), Place("коробки")
    pack = Transition(
        "комплектування",
        IMMEDIATE,
        inputs=[Arc(parts, weight=3)],
        outputs=[Arc(kits), Arc(boxes, weight=2)],
    )
    model = PetriObjectModel([PetriObject("o", [parts, kits, boxes], [pack])])
    model.advance(0.0)
    assert (parts.tokens, kits.tokens, boxes.tokens) == (1, 2, 4)


def test_outputs_of_one_moment_precede_starts():
    """Обидва виходи в момент 1 відбуваються до запуску, тож вибирається вищий r."""
    first, second, out = Place("перший", 1), Place("другий", 1), Place("вихід")
    ready_low, ready_high = Place("готово 0"), Place("готово 1")
    device = Place("пристрій", 1)
    stages = [
        Transition(name, Constant(1.0), inputs=[Arc(start)], outputs=[Arc(ready)])
        for name, start, ready in (("a", first, ready_low), ("b", second, ready_high))
    ]
    low = Transition(
        "низький",
        Constant(5.0),
        inputs=[Arc(ready_low), Arc(device)],
        outputs=[Arc(out)],
    )
    high = Transition(
        "високий",
        Constant(5.0),
        inputs=[Arc(ready_high), Arc(device)],
        outputs=[Arc(out)],
        priority=1,
    )
    places = [first, second, ready_low, ready_high, device, out]
    model = PetriObjectModel([PetriObject("o", places, [*stages, low, high])])
    model.advance(1.0)
    assert (high.started, low.started) == (1, 0)


def test_objects_can_be_simulated_by_a_new_model():
    place, out = Place("вхід", 2), Place("вихід")
    move = Transition("рух", Constant(1.0), inputs=[Arc(place)], outputs=[Arc(out)])
    obj = PetriObject("o", [place, out], [move])
    PetriObjectModel([obj])
    model = PetriObjectModel([obj])
    model.advance(1.0)
    assert out.tokens == 2


def test_duplicate_input_arcs_are_rejected():
    place = Place("вхід")
    with pytest.raises(ValueError, match="від однієї позиції"):
        Transition("t", IMMEDIATE, inputs=[Arc(place), Arc(place)])


def test_endless_immediate_cycle_is_reported(monkeypatch):
    monkeypatch.setattr("petri.model.MAX_STARTS_PER_STEP", 100)
    place = Place("кільце", 1)
    spin = Transition("оберт", IMMEDIATE, inputs=[Arc(place)], outputs=[Arc(place)])
    model = PetriObjectModel([PetriObject("o", [place], [spin])])
    with pytest.raises(RuntimeError, match="миттєвий цикл"):
        model.advance(1.0)


def test_reset_statistics_keeps_marking():
    place = Place("p", 2)
    model = PetriObjectModel([PetriObject("o", [place], [])])
    model.advance(3.0)
    model.reset_statistics()
    model.advance(5.0)
    assert place.marking.mean(5.0) == pytest.approx(2.0)
    assert place.deposited == 0
