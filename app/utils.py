import requests
from io import BytesIO
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import A4

from django.core.mail import EmailMessage
from django.conf import settings


# =========================================================
# ADMIN TELEGRAM ALERT
# =========================================================
def send_admin_telegram_alert(booking, payment_id, resend=False):
    tag = "🔁 RECEIPT RESENT" if resend else "💰 PAYMENT RECEIVED"

    message = f"""
{tag}

🏨 Resort: {booking.resort.name}
📦 Package: {booking.package.name if booking.package else "N/A"}

👤 Guest: {booking.guest_name}
📧 Email: {booking.guest_email}
📅 Visit Date: {booking.visiting_date}

👨 Adults: {booking.adults}
🧒 Children: {booking.children}

💰 Advance Paid: ₹{booking.advance_paid}
💳 Payment ID: {payment_id}
🆔 Booking ID: {booking.id}
"""

    requests.post(
        f"https://api.telegram.org/bot{settings.TELEGRAM_BOT_TOKEN}/sendMessage",
        data={
            "chat_id": settings.TELEGRAM_ADMIN_CHAT_ID,
            "text": message
        }
    )


# =========================================================
# CUSTOMER CONFIRMATION EMAIL
# =========================================================
def send_customer_booking_email(booking, payment_id):
    subject = f"TripOn Booking Confirmed – {booking.resort.name}"

    html_body = f"""
    <div style="font-family:Arial,sans-serif;background:#f9fafb;padding:20px;">
      <div style="max-width:620px;margin:auto;background:#ffffff;
                  border-radius:14px;padding:26px;border:1px solid #e5e7eb;">

        <h2 style="color:#0f766e;text-align:center;">✅ Booking Confirmed</h2>

        <p>Dear <strong>{booking.guest_name}</strong>,</p>

        <p>Your booking with <strong>TripOn</strong> is confirmed. Below are your details:</p>

        <hr>

        <p><strong>Resort:</strong> {booking.resort.name}</p>
        <p><strong>Package:</strong> {booking.package.name if booking.package else "N/A"}</p>
        <p><strong>Visit Date:</strong> {booking.visiting_date}</p>

        <p><strong>Adults:</strong> {booking.adults}</p>
        <p><strong>Children:</strong> {booking.children}</p>

        <p><strong>Advance Paid:</strong> ₹{booking.advance_paid}</p>
        <p><strong>Remaining Amount:</strong> ₹{booking.pending_amount} (Pay at resort)</p>

        <p><strong>Booking ID:</strong> #{booking.id}</p>

        <hr>

        <h4>Important Instructions</h4>
        <ul>
          <li>Carry a valid photo ID</li>
          <li>Arrive on the booked date</li>
          <li>Advance amount is non-refundable</li>
          <li>Pay remaining amount at resort check-in</li>
        </ul>

        <p style="margin-top:18px;">
          📄 <strong>Receipt:</strong><br>
          My Bookings → Download Receipt
        </p>

        <p style="margin-top:26px;">
          Thank you for choosing <strong>TripOn</strong>.<br>
          We wish you a wonderful stay!
        </p>

        <p style="font-size:12px;color:#6b7280;margin-top:20px;">
          This is an automated email. Please do not reply.
        </p>

      </div>
    </div>
    """

    email = EmailMessage(
        subject=subject,
        body=html_body,
        from_email=settings.DEFAULT_FROM_EMAIL,
        to=[booking.guest_email],
    )

    email.content_subtype = "html"
    email.send(fail_silently=False)


# =========================================================
# PDF RECEIPT GENERATOR (OPTIONAL ATTACHMENT)
# =========================================================
def generate_receipt_pdf(booking, payment_id):
    buffer = BytesIO()
    p = canvas.Canvas(buffer, pagesize=A4)
    width, height = A4

    p.setFont("Helvetica-Bold", 20)
    p.drawString(40, height - 60, "TripOn – Booking Receipt")

    p.setFont("Helvetica", 11)
    y = height - 120

    rows = [
        ("Booking ID", booking.id),
        ("Resort", booking.resort.name),
        ("Package", booking.package.name if booking.package else "N/A"),
        ("Visit Date", booking.visiting_date),
        ("Adults", booking.adults),
        ("Children", booking.children),
        ("Advance Paid", f"₹{booking.advance_paid}"),
        ("Pending at Resort", f"₹{booking.pending_amount}"),
        ("Transaction ID", payment_id),
    ]

    for label, value in rows:
        p.drawString(40, y, f"{label}:")
        p.drawString(220, y, str(value))
        y -= 22

    p.setFont("Helvetica", 10)
    p.drawString(
        40,
        y - 20,
        "⚠️ Advance amount is non-refundable. Please arrive on the booked date."
    )

    p.showPage()
    p.save()
    buffer.seek(0)
    return buffer
