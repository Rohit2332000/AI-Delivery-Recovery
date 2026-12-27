
from app.agents.intent_classifier import IntentClassifier


def test_stop_is_detected():
    assert IntentClassifier.detect_opt_out("STOP") is True


def test_stop_messaging_is_detected():
    assert IntentClassifier.detect_opt_out("Stop messaging me") is True


def test_unsubscribe_is_detected():
    assert IntentClassifier.detect_opt_out("unsubscribe") is True


def test_hindi_opt_out_is_detected():
    assert IntentClassifier.detect_opt_out("मैसेज बंद करो") is True


def test_normal_message_is_not_opt_out():
    assert IntentClassifier.detect_opt_out("Please deliver tomorrow") is False


def test_reschedule_message_is_not_opt_out():
    assert IntentClassifier.detect_opt_out("Kal evening delivery kar dena") is False


def test_empty_message_is_not_opt_out():
    assert IntentClassifier.detect_opt_out("") is False


def test_opt_out_with_punctuation():
    assert IntentClassifier.detect_opt_out("STOP!") is True
