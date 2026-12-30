'''
Copyright (C) 2026 Rimantas Rimkevičius

This program is free software: you can redistribute it and/or modify
it under the terms of the GNU General Public License as published by
the Free Software Foundation, either version 3 of the License, or
(at your option) any later version.

This program is distributed in the hope that it will be useful,
but WITHOUT ANY WARRANTY; without even the implied warranty of
MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE. See the
GNU General Public License for more details.

You should have received a copy of the GNU General Public License
along with this program. If not, see https://www.gnu.org/licenses/
'''

from common import FORMAT, BUFFER

def format_msg(msg: str) -> bytes:
    """Užpildo žinutę iki buferio dydžio ir užkoduoja ją.

    Args:
        msg: Siunčiamas tekstas.

    Returns:
        Užkoduota fiksuoto dydžio žinutė.
    """
    return str( msg + ' ' * (BUFFER - len(msg)) ).encode(FORMAT)

queue = []

def start_sending() -> None:
    """Nuolat siųsti laukiančias žinutes visiems jų gavėjų socket'ams.

    Returns:
        Nieko negrąžina.
    """
    global queue
    while 1:
        if len(queue) > 0:
            sockets, msg = queue[0]
            
            for socket in sockets:
                try:
                    socket.send(format_msg(msg))
                except ConnectionError:
                    pass

            queue.pop(0)
