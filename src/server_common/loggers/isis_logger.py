"""
Access to external loggers at ISIS
"""

import codecs

# This file is part of the ISIS IBEX application.
# Copyright (C) 2012-2016 Science & Technology Facilities Council.
# All rights reserved.
#
# This program is distributed in the hope that it will be useful.
# This program and the accompanying materials are made available under the
# terms of the Eclipse Public License v1.0 which accompanies this distribution.
# EXCEPT AS EXPRESSLY SET FORTH IN THE ECLIPSE PUBLIC LICENSE V1.0, THE PROGRAM
# AND ACCOMPANYING MATERIALS ARE PROVIDED ON AN "AS IS" BASIS, WITHOUT WARRANTIES
# OR CONDITIONS OF ANY KIND.  See the Eclipse Public License v1.0 for more details.
#
# You should have received a copy of the Eclipse Public License v1.0
# along with this program; if not, you can obtain a copy from
# https://www.eclipse.org/org/documents/epl-v10.php or
# http://opensource.org/licenses/eclipse-1.0.php
import datetime
import socket
from concurrent.futures import ThreadPoolExecutor

from server_common.loggers.logger import Logger

# Server for the log servers
LOCALHOST = "127.0.0.1"

# TCP Port for the epics message logger
MESSAGE_LOG_LOGGER_PORT = 7004

# TCP for the put log logger
PUT_LOG_LOGGER_PORT = 7011


class IsisLogger(Logger):
    """
    Log messages into the IBEX server message log
    """

    executor = None

    def __init__(
        self, logger_port: int = MESSAGE_LOG_LOGGER_PORT, ioc_name: str = "BLOCKSRV"
    ) -> None:
        super().__init__()
        self.ioc_log_host = LOCALHOST
        self.ioc_log_port = logger_port
        self.sock = None
        self._ioc_name = ioc_name
        self.start_thread_pool()

    @classmethod
    def start_thread_pool(cls) -> None:
        """
        Start the thread pool if not started
        """
        if cls.executor is None:
            cls.executor = ThreadPoolExecutor(max_workers=1)

    @classmethod
    def stop_thread_pool(cls) -> None:
        """
        Stop the thread pool; wait for pool to finish
        """
        if cls.executor is not None:
            cls.executor.shutdown(wait=True)
            cls.executor = None

    def write_to_log(self, message: str, severity: str = "INFO", src: str | None = None) -> None:
        """Writes a message to the IOC log. It is preferable to use print_and_log for
           easier debugging.
        Args:
            message (string): message to write to the log
            severity (string, optional): Gives the severity of the message.
            Expected severities are MAJOR, MINOR and INFO. Default severity is INFO
            src (string, optional): Gives the source of the message. Defaults to loggers source.
        """
        if src is None:
            src = self._ioc_name
        msg_time = datetime.datetime.now()
        assert IsisLogger.executor is not None
        IsisLogger.executor.submit(
            self._queued_write_to_log,
            message,
            severity,
            src,
            msg_time,
        )

    def _queued_write_to_log(
        self, message: str, severity: str, src: str, msg_time: datetime.datetime
    ) -> None:
        if severity not in ["INFO", "MINOR", "MAJOR", "FATAL"]:
            print("write_to_ioc_log: invalid severity ", severity)
            return
        msg_time_str = msg_time.isoformat()
        if msg_time.utcoffset() is None:
            msg_time_str += "Z"

        xml = '<?xml version="1.0" encoding="UTF-8"?>'
        xml += "<message>"
        xml += f"<clientName>{src}</clientName>"
        xml += f"<severity>{severity}</severity>"
        xml += f"<contents><![CDATA[{message}]]></contents>"
        xml += "<type>ioclog</type>"
        xml += f"<eventTime>{msg_time_str}</eventTime>"
        xml += "</message>\n"

        if self.sock is not None:
            try:
                self.sock.sendall(codecs.encode(xml, "utf-8"))
                return
            except OSError:
                self.sock.close()
                self.sock = None

        try:
            self.sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            self.sock.connect((self.ioc_log_host, self.ioc_log_port))
            self.sock.sendall(codecs.encode(xml, "utf-8"))
            return
        except OSError as ex:
            print(f'While trying to log: "{message}" got {ex}')
            if self.sock is not None:
                self.sock.close()
                self.sock = None


class IsisPutLog:
    """
    ISIS Put Log records puts to a PV from sources external to the IOC/server.
    These are ultimately written to the put log if the ISIS IOC Log Sever is running.
    """

    def __init__(self, ioc_name: str) -> None:
        self.logger = IsisLogger(PUT_LOG_LOGGER_PORT, ioc_name)
        self._ioc_name = ioc_name

    def write_pv_put(self, pv_name: str, new_value: float | str, old_value: float | str) -> None:
        """
        Write a pv put to the put log
        Args:
            pv_name: name of the pv (should include instrument and server prefix)
            new_value: new value
            old_value:  original value
        """
        time_now = datetime.datetime.now()
        time_str = time_now.strftime("%d-%b-%y %H:%M:%S")
        message = f"{time_str} {LOCALHOST} {self._ioc_name} {pv_name} {new_value} {old_value}"
        self.logger.write_to_log(message)
