import qrcode
import os
from io import BytesIO
import base64
from datetime import datetime


def generate_qr_code(ticket_data):
    """Генерация QR-кода для билета"""
    qr = qrcode.QRCode(
        version=1,
        error_correction=qrcode.constants.ERROR_CORRECT_L,
        box_size=10,
        border=4,
    )

    qr.add_data(ticket_data)
    qr.make(fit=True)

    img = qr.make_image(fill_color="black", back_color="white")

    # Сохраняем в BytesIO
    buffer = BytesIO()
    img.save(buffer, format='PNG')
    buffer.seek(0)

    # Конвертируем в base64 для HTML
    img_str = base64.b64encode(buffer.getvalue()).decode()

    return f"data:image/png;base64,{img_str}"


def generate_ticket_data(ticket):
    """Генерация данных для QR-кода"""
    data = {
        'ticket_number': ticket.ticket_number,
        'match': f"{ticket.match.home_team.name} vs {ticket.match.away_team.name}",
        'date': ticket.match.date.strftime('%d.%m.%Y %H:%M'),
        'sector': ticket.sector,
        'row': ticket.row,
        'seat': ticket.seat,
        'price': ticket.price,
        'user': ticket.user.username
    }
    return str(data)


def create_ticket_pdf(ticket):
    """Создание PDF билета (заглушка - можно реализовать с reportlab)"""
    # Пока возвращаем HTML представление
    return f"""
    <div style='border: 2px solid #000; padding: 20px; text-align: center;'>
        <h2>🎫 Электронный билет</h2>
        <p><strong>Номер билета:</strong> {ticket.ticket_number}</p>
        <p><strong>Матч:</strong> {ticket.match.home_team.name} vs {ticket.match.away_team.name}</p>
        <p><strong>Дата:</strong> {ticket.match.date.strftime('%d.%m.%Y %H:%M')}</p>
        <p><strong>Место:</strong> {ticket.match.location}</p>
        <p><strong>Ваше место:</strong> Сектор {ticket.sector}, Ряд {ticket.row}, Место {ticket.seat}</p>
        <p><strong>Цена:</strong> {ticket.price} руб.</p>
    </div>
    """