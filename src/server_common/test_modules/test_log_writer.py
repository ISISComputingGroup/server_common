import os
import re
import unittest
from datetime import datetime
from unittest.mock import Mock, patch

from server_common.loggers.isis_logger import IsisLogger, IsisPutLog

TEMP_FOLDER = os.path.join("C:\\", "instrument", "var", "tmp", "autosave_tests")


class TestISISLog(unittest.TestCase):
    def setUp(self) -> None:
        IsisLogger.executor = None
        IsisLogger.start_thread_pool()

    @patch("socket.socket")
    def test_GIVEN_logger_WHEN_message_sent_THEN_message_contents_is_correct(
        self, socket_mock
    ) -> None:
        message = "my message"

        logger = IsisLogger()
        mock_socket = Mock()
        socket_mock.return_value = mock_socket

        logger.write_to_log(message)
        logger.stop_thread_pool()

        sent_xml = mock_socket.sendall.call_args[0][0]
        assert message in str(sent_xml)

    @patch("socket.socket")
    def test_GIVEN_logger_WHEN_message_sent_THEN_connection_on_logger_port_is_opened_and_not_closed(
        self, socket_mock
    ) -> None:
        logger = IsisLogger()
        mock_socket = Mock()
        socket_mock.return_value = mock_socket

        logger.write_to_log("hi")
        logger.stop_thread_pool()

        mock_socket.connect.assert_called_once_with(("127.0.0.1", 7004))

        mock_socket.close.assert_not_called()

    @patch("socket.socket")
    def test_GIVEN_logger_WHEN_message_not_sent_THEN_connection_on_logger_port_is_opened_and_closed(
        self, socket_mock
    ) -> None:
        logger = IsisLogger()
        mock_socket = Mock()
        mock_socket.sendall = Mock(side_effect=OSError)
        socket_mock.return_value = mock_socket

        logger.write_to_log("hi")
        logger.stop_thread_pool()

        mock_socket.connect.assert_called_once_with(("127.0.0.1", 7004))
        mock_socket.close.assert_called_once()

    @patch("socket.socket")
    def test_GIVEN_logger_WHEN_message_sent_THEN_message_contains_ioc_name(
        self, socket_mock
    ) -> None:
        expected_ioc_name = "my_ioc_name"

        logger = IsisLogger()
        mock_socket = Mock()
        socket_mock.return_value = mock_socket

        assert logger is not None
        logger.write_to_log("message", src=expected_ioc_name)
        IsisLogger.executor.shutdown(wait=True)

        sent_xml = mock_socket.sendall.call_args[0][0]
        assert expected_ioc_name in str(sent_xml)

    @patch("socket.socket")
    def test_GIVEN_logger_with_ioc_name_WHEN_message_sent_THEN_message_contains_ioc_name(
        self, socket_mock
    ) -> None:
        expected_ioc_name = "my_ioc_name"

        logger = IsisLogger(ioc_name=expected_ioc_name)
        mock_socket = Mock()
        socket_mock.return_value = mock_socket

        assert logger is not None
        logger.write_to_log("message")
        IsisLogger.executor.shutdown(wait=True)

        sent_xml = mock_socket.sendall.call_args[0][0]
        assert expected_ioc_name in str(sent_xml)

    @patch("socket.socket")
    def test_GIVEN_logger_with_ioc_name_WHEN_message_sent_with_ioc_name_THEN_message_contains_sent_ioc_name(
        self, socket_mock
    ) -> None:
        expected_ioc_name = "my_ioc_name"

        logger = IsisLogger(ioc_name=expected_ioc_name)
        mock_socket = Mock()
        socket_mock.return_value = mock_socket

        logger.write_to_log("message", src=expected_ioc_name)
        IsisLogger.executor.shutdown(wait=True)

        sent_xml = mock_socket.sendall.call_args[0][0]
        assert expected_ioc_name in str(sent_xml)

    @patch("socket.socket")
    @patch("datetime.datetime")
    def test_GIVEN_isis_put_log_WHEN_pv_set_THEN_message_is_correct(
        self, datetime_mock, socket_mock
    ) -> None:
        expected_ioc_name = "my_ioc_name"
        expected_date = "10-Jan-19 12:34:56"
        datetime_mock.now.return_value = datetime(2019, 1, 10, 12, 34, 56)
        pv_name = "pv:name"
        new_value = 19
        old_value = 10.23
        expected_message = (
            f"{expected_date} 127.0.0.1 {expected_ioc_name} {pv_name} {new_value} {old_value}"
        )

        logger = IsisPutLog(expected_ioc_name)
        mock_socket = Mock()
        socket_mock.return_value = mock_socket

        logger.write_pv_put(pv_name, new_value, old_value)
        IsisLogger.executor.shutdown(wait=True)

        sent_xml = mock_socket.sendall.call_args[0][0]
        match = re.search(r"<!\[CDATA\[(.*)\]\]>", str(sent_xml))
        assert match is not None
        assert match.group(1) == expected_message
