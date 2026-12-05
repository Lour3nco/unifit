from datetime import datetime

from sqlalchemy import BigInteger, Boolean, DateTime, LargeBinary, String, func
from sqlalchemy.dialects.postgresql import ENUM
from sqlalchemy.orm import Mapped, deferred, mapped_column

from .database import DB_SCHEMA, Base
from .perfis import valores_enum

PerfilUsuario = ENUM(
    *valores_enum(),
    name="perfil_usuario",
    schema=DB_SCHEMA,
    create_type=False,  # o tipo já existe no banco
)


class Usuario(Base):
    """Tabela "unifit".usuarios, igual ao print do banco."""
    __tablename__ = "usuarios"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)  # bigserial
    nome: Mapped[str] = mapped_column(String(120))
    email: Mapped[str] = mapped_column(String(150), unique=True, index=True)
    senha_hash: Mapped[str] = mapped_column(String(255))
    perfil: Mapped[str] = mapped_column(PerfilUsuario)
    ativo: Mapped[bool] = mapped_column(Boolean, default=True)
    criado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=func.now())
    # migração 011. "deferred": a foto (bytes) só é lida quando alguém pede, não em cada requisição autenticada
    foto: Mapped[bytes | None] = deferred(mapped_column(LargeBinary, nullable=True))
    foto_atualizada_em: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    # migração 015: "sair de todos os aparelhos" e verificação em duas etapas (TOTP)
    sessoes_validas_desde: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    totp_segredo: Mapped[str | None] = deferred(mapped_column(String(64), nullable=True))
    totp_ativo: Mapped[bool] = mapped_column(Boolean, default=False)
    totp_ultimo_passo: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
