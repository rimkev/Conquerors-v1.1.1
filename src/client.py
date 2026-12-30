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

import socket
from common import FORMAT, BUFFER, PORT

game_status = 'MENIU'

def connect(server_ip: str) -> str:
    """Prisijungia prie žaidimo serverio.

    Args:
        server_ip: Serverio IP adresas.

    Returns:
        ``"success"`` sėkmei arba ``"fail"`` ryšio klaidai.
    """
    global client
    try:
        client = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        client.settimeout(2) # 2 sekundes jungimuisi, kad neatsibostu laukti
        client.connect((server_ip, PORT))
        client.settimeout(None) # kai sekmingai prisijungia, grazinu timeout i iprasta reiksme, kuri leidzia klientui laukti kiek tik reikia sekanciu paketu is serverio po prisijungimo
        return 'success'
    except (socket.gaierror, TimeoutError, OSError):
        return 'fail'

def disconnect() -> None:
    """Uždaro aktyvų serverio kliento ryšį.

    Returns:
        Nieko negrąžina.
    """
    client.close()

def is_connected() -> bool: # patikrinu ryšį su serveriu
    """Tikrina, ar kliento socket'as vis dar gali siųsti duomenis.

    Returns:
        ``True``, kai ryšys galioja, kitu atveju ``False``.
    """
    try:
        client.send(format_msg('ping'))
        return True
    except ConnectionError:
        return False

def format_msg(msg: str) -> bytes:
    """Užpildo ir užkoduoja žinutę kliento-serverio protokole.

    Args:
        msg: Žinutės turinys be protokolo būsenos priešdėlio.

    Returns:
        UTF-8 simbolių kodo eilutė su fiksuoto dydžio buferiu.
    """
    message = f'{game_status}#{msg}'
    return str( message + ' ' * (BUFFER - len(message)) ).encode(FORMAT)
def send(msg: str) -> None:
    """Nusiunčia formatuotą žinutę serveriui.

    Args:
        msg: Žinutės turinys.

    Returns:
        Nieko negrąžina.
    """
    client.send(format_msg(msg))

def recv() -> str:
    """Priima žinutę iš serverio ir pašalina tarpus.

    Returns:
        Dekoduota serverio žinutės eilutė.
    """
    return client.recv(BUFFER).decode(FORMAT).strip()
