"""banco/schema.sql monta um banco isolado: nada do schema dos testes aponta para outro schema.

Já aconteceu (Sprint 10): o exportador escrevia `REFERENCES unifit.usuarios` e `nextval('unifit.x_seq')` sem aspas,
a troca de "unifit" pelo schema temporário não pegava, e os testes usavam chaves e sequências do banco real.
"""
from sqlalchemy import text

from conftest import SCHEMA


def test_chaves_estrangeiras_ficam_no_proprio_schema(db):
    fora = db.execute(text("""
        select con.conname, ref_ns.nspname from pg_constraint con
        join pg_class rel on rel.oid = con.conrelid join pg_namespace ns on ns.oid = rel.relnamespace
        join pg_class ref on ref.oid = con.confrelid join pg_namespace ref_ns on ref_ns.oid = ref.relnamespace
        where con.contype = 'f' and ns.nspname = :s and ref_ns.nspname <> :s"""), {"s": SCHEMA}).all()
    assert fora == []


def test_valores_padrao_usam_sequencias_do_proprio_schema(db):
    fora = db.execute(text("""
        select table_name, column_name, column_default from information_schema.columns
        where table_schema = :s and column_default like 'nextval%' and column_default not like :proprio"""),
                      {"s": SCHEMA, "proprio": f"%{SCHEMA}.%"}).all()
    assert fora == []


def test_todas_as_tabelas_tem_rls(db):
    sem_rls = db.execute(text("""
        select c.relname from pg_class c join pg_namespace n on n.oid = c.relnamespace
        where n.nspname = :s and c.relkind = 'r' and not c.relrowsecurity"""), {"s": SCHEMA}).scalars().all()
    assert sem_rls == []
