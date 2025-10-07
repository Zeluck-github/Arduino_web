from __future__ import annotations

from contextlib import contextmanager
from typing import Iterable, List

from pymodbus.client import ModbusTcpClient
from pymodbus.exceptions import ModbusException


class ModbusCommunicationError(RuntimeError):
    """Raised when the Modbus client cannot reach the controller."""


class ModbusController:
    """Thin helper around :class:`ModbusTcpClient` for the LED map."""

    def __init__(self, host: str, port: int, coil_offset: int, coil_count: int) -> None:
        self.host = host
        self.port = port
        self.coil_offset = coil_offset
        self.coil_count = coil_count

    @contextmanager
    def _client(self) -> Iterable[ModbusTcpClient]:
        client = ModbusTcpClient(host=self.host, port=self.port)

        if not client.connect():
            client.close()
            raise ModbusCommunicationError("Impossible de se connecter au serveur Modbus")

        try:
            yield client
        finally:
            client.close()

    def read_states(self) -> List[bool]:
        """Read the current LED states from the Modbus server."""

        try:
            with self._client() as client:
                response = client.read_coils(address=self.coil_offset, count=self.coil_count)
        except ModbusException as exc:  # pragma: no cover - defensive
            raise ModbusCommunicationError(str(exc)) from exc

        if response.isError():  # pragma: no cover - handled by pymodbus
            raise ModbusCommunicationError(f"Erreur de lecture Modbus : {response}")

        return response.bits[: self.coil_count]

    def write_state(self, coil_index: int, value: bool) -> None:
        """Write a single coil by its absolute index from the configured offset."""

        if coil_index < 0 or coil_index >= self.coil_count:
            raise ValueError("coil_index hors limites")

        try:
            with self._client() as client:
                response = client.write_coil(address=self.coil_offset + coil_index, value=value)
        except ModbusException as exc:  # pragma: no cover - defensive
            raise ModbusCommunicationError(str(exc)) from exc

        if response.isError():  # pragma: no cover - handled by pymodbus
            raise ModbusCommunicationError(f"Erreur d'écriture Modbus : {response}")

    def write_states(self, values: Iterable[bool]) -> None:
        """Write multiple coils starting at the configured offset."""

        values_list = list(values)

        if len(values_list) > self.coil_count:
            raise ValueError("Trop de valeurs fournies pour write_states")

        try:
            with self._client() as client:
                response = client.write_coils(address=self.coil_offset, values=values_list)
        except ModbusException as exc:  # pragma: no cover - defensive
            raise ModbusCommunicationError(str(exc)) from exc

        if response.isError():  # pragma: no cover - handled by pymodbus
            raise ModbusCommunicationError(f"Erreur d'écriture multiple Modbus : {response}")
