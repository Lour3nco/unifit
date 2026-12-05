"""Recusa de senhas muito comuns (R6 de docs/seguranca.md, Sprint 09).

Ter 8 caracteres não basta: "12345678" e "senha123" estão no topo das listas de senhas vazadas e caem nas
primeiras tentativas de um ataque de dicionário. A lista abaixo junta as mais usadas no Brasil e no mundo
(só as com 8 caracteres ou mais, porque as menores já são recusadas pelo tamanho) e palavras do próprio sistema.
"""
import re

COMUNS = frozenset({
    "12345678", "123456789", "1234567890", "12341234", "123123123", "11111111", "00000000", "88888888",
    "87654321", "98765432", "147258369", "123456123", "102030405", "1020304050", "12344321", "11223344",
    "password", "password1", "password123", "passw0rd", "p@ssw0rd", "qwertyui", "qwerty123", "qwertyuiop",
    "asdfghjk", "asdfasdf", "zxcvbnm1", "1q2w3e4r", "1q2w3e4r5t", "q1w2e3r4", "abcd1234", "abc12345",
    "a1b2c3d4", "iloveyou", "sunshine", "princess", "football", "baseball", "superman", "whatever",
    "trustno1", "starwars", "dragon123", "welcome1", "letmein1", "admin123", "administrador", "changeme",
    "senha123", "senha1234", "senha12345", "minhasenha", "mudar123", "trocar123", "brasil123", "flamengo",
    "corinthians", "palmeiras", "saopaulo", "vasco123", "gremio123", "cruzeiro", "botafogo", "amor1234",
    "deusefiel", "jesus123", "familia1", "academia", "academia1", "academia123", "unifit123", "unifit2026",
    "mudar@123", "senha@123", "admin@123",
})


def _normalizada(senha: str) -> str:
    return senha.strip().lower()


def eh_comum(senha: str) -> bool:
    """Lista de senhas vazadas, ou um caractere só repetido ("aaaaaaaa")."""
    normalizada = _normalizada(senha)
    return normalizada in COMUNS or re.fullmatch(r"(.)\1*", normalizada) is not None


def recusar_comum(senha: str) -> str:
    if eh_comum(senha):
        raise ValueError("Essa senha é muito comum e fácil de adivinhar. Escolha outra.")
    return senha
