from models import db, CreditTransaction
from config import Config


def check_credits(user, page_count):
    """Verifica se o usuário tem créditos suficientes."""
    if user.is_superadmin:
        return True, 0.0

    cost = page_count * Config.CREDIT_COST_PER_PAGE
    return user.credits >= cost, cost


def deduct_credits(user, page_count, conversion_id):
    """Deduz créditos do usuário pela conversão."""
    if user.is_superadmin:
        transaction = CreditTransaction(
            user_id=user.id,
            amount=0,
            balance_after=user.credits,
            description=f'Conversão de {page_count} páginas (SuperAdmin - sem custo)',
            conversion_id=conversion_id
        )
        db.session.add(transaction)
        db.session.commit()
        return 0.0

    cost = page_count * Config.CREDIT_COST_PER_PAGE
    user.credits -= cost

    transaction = CreditTransaction(
        user_id=user.id,
        amount=-cost,
        balance_after=user.credits,
        description=f'Conversão de {page_count} páginas (R$ {Config.CREDIT_COST_PER_PAGE:.2f}/página)',
        conversion_id=conversion_id
    )
    db.session.add(transaction)
    db.session.commit()

    return cost


def add_credits(user, amount, description='Créditos adicionados pelo administrador'):
    """Adiciona créditos ao usuário."""
    user.credits += amount

    transaction = CreditTransaction(
        user_id=user.id,
        amount=amount,
        balance_after=user.credits,
        description=description
    )
    db.session.add(transaction)
    db.session.commit()

    return user.credits


def get_transaction_history(user_id, limit=50):
    """Retorna o histórico de transações do usuário."""
    return CreditTransaction.query.filter_by(user_id=user_id)\
        .order_by(CreditTransaction.created_at.desc())\
        .limit(limit)\
        .all()
