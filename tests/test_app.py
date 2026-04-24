from queueussy.app import QueueApp


def test_app_instantiates():
    app = QueueApp()
    assert app is not None
