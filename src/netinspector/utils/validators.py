"""Input validation helpers; all user input is treated as data, never shell code."""
import ipaddress
import re

_DOMAIN = re.compile(r"(?=.{1,253}\.?$)(?:[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?\.)+[A-Za-z]{2,63}\.?$")


def parse_ip(value: str):
    try:
        return ipaddress.ip_address(value.strip())
    except ValueError as exc:
        raise ValueError("Dirección IP no válida") from exc


def validate_domain(value: str) -> str:
    value = value.strip().rstrip(".")
    if not _DOMAIN.fullmatch(value):
        raise ValueError("Dominio no válido")
    return value.lower()


def validate_dns_name(value: str) -> str:
    try:
        return str(parse_ip(value))
    except ValueError:
        return validate_domain(value)
