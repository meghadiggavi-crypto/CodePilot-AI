import io
import pandas as pd
import streamlit as st
from datetime import datetime

# ReportLab imports for PDF generation
from reportlab.lib.pagesizes import letter
from reportlab.lib import colors
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle

from database import get_db_connection



def get_dashboard_metrics():
    """Fetches summary metrics for the dashboard."""
    with get_db_connection() as conn:
        cursor = conn.cursor()

        cursor.execute("SELECT COUNT(*) FROM products")
        total_products = cursor.fetchone()[0]

        cursor.execute("SELECT SUM(quantity) FROM products")
        result = cursor.fetchone()[0]
        total_stock = result if result else 0

        cursor.execute(
            "SELECT COUNT(*) FROM products WHERE quantity <= min_stock_level"
        )
        low_stock_count = cursor.fetchone()[0]

        cursor.execute(
            "SELECT COUNT(*) FROM suppliers WHERE status = 'Active'"
        )
        total_suppliers = cursor.fetchone()[0]

        return {
            "total_products": total_products,
            "total_stock": total_stock,
            "low_stock_count": low_stock_count,
            "total_suppliers": total_suppliers
        }


def get_recent_movements(limit=5):
    """Fetches recent stock movements."""
    query = """
        SELECT sm.id, sm.transaction_date,
               p.name AS product_name,
               sm.transaction_type, sm.quantity, u.username
        FROM stock_movements sm
        JOIN products p ON sm.product_id = p.id
        LEFT JOIN users u ON sm.user_id = u.id
        ORDER BY sm.transaction_date DESC
        LIMIT ?
    """

    with get_db_connection() as conn:
        return pd.read_sql_query(query, conn, params=(limit,))


def get_low_stock_products():
    """Fetches products at or below minimum stock level."""
    query = """
        SELECT p.id, p.name, p.sku,
               c.name AS category_name,
               p.quantity, p.min_stock_level, p.selling_price
        FROM products p
        LEFT JOIN categories c ON p.category_id = c.id
        WHERE p.quantity <= p.min_stock_level
        ORDER BY p.quantity ASC
    """

    with get_db_connection() as conn:
        return pd.read_sql_query(query, conn)


def get_all_inventory():
    """Fetches complete inventory status."""
    query = """
        SELECT p.id, p.name, p.sku,
               c.name AS category_name,
               p.quantity, p.min_stock_level,
               p.purchase_price, p.selling_price
        FROM products p
        LEFT JOIN categories c ON p.category_id = c.id
        ORDER BY p.name ASC
    """

    with get_db_connection() as conn:
        return pd.read_sql_query(query, conn)


def get_stock_movement_history(start_date=None, end_date=None):
    """Fetches full or filtered stock movement history."""
    query = """
        SELECT sm.id, sm.transaction_date,
               p.name AS product_name, p.sku,
               sm.transaction_type, sm.quantity, u.username
        FROM stock_movements sm
        JOIN products p ON sm.product_id = p.id
        LEFT JOIN users u ON sm.user_id = u.id
    """

    params = []

    if start_date and end_date:
        query += """
            WHERE date(sm.transaction_date)
            BETWEEN date(?) AND date(?)
        """
        params.extend([str(start_date), str(end_date)])

    query += " ORDER BY sm.transaction_date DESC"

    with get_db_connection() as conn:
        return pd.read_sql_query(query, conn, params=params)



def generate_pdf_report(title, df):
    """Generates a PDF report from a Pandas DataFrame using ReportLab and returns bytes."""
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=letter, rightMargin=30, leftMargin=30, topMargin=30, bottomMargin=30)
    elements = []

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        'ReportTitle',
        parent=styles['Heading1'],
        fontSize=18,
        textColor=colors.HexColor('#1f77b4'),
        spaceAfter=12,
        alignment=1
    )
    meta_style = ParagraphStyle(
        'ReportMeta',
        parent=styles['Normal'],
        fontSize=10,
        textColor=colors.gray,
        spaceAfter=15,
        alignment=1
    )

    elements.append(Paragraph(title, title_style))
    elements.append(Paragraph(f"Generated on: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}", meta_style))
    elements.append(Spacer(1, 10))

    if df.empty:
        elements.append(Paragraph("No data available for this report.", styles['Normal']))
    else:
        # Prepare table data
        headers = list(df.columns)
        data = [headers]
        for _, row in df.iterrows():
            data.append([str(val) for val in row])

        table = Table(data, repeatRows=1)
        table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#1f77b4')),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
            ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, 0), 10),
            ('BOTTOMPADDING', (0, 0), (-1, 0), 8),
            ('BACKGROUND', (0, 1), (-1, -1), colors.HexColor('#f9f9f9')),
            ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#dddddd')),
            ('FONTNAME', (0, 1), (-1, -1), 'Helvetica'),
            ('FONTSIZE', (0, 1), (-1, -1), 8),
            ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor('#f4f4f4')])
        ]))
        elements.append(table)

    doc.build(elements)
    buffer.seek(0)
    return buffer.getvalue()


def render_dashboard_tab():
    """Renders the Streamlit Dashboard view."""
    st.subheader("📊 Inventory Dashboard")
    
    metrics = get_dashboard_metrics()
    
    col1, col2, col3, col4 = st.columns(4)
    with col1:
        st.metric("Total Products", metrics["total_products"])
    with col2:
        st.metric("Total Stock Units", metrics["total_stock"])
    with col3:
        st.metric("Low-Stock Alerts", metrics["low_stock_count"], delta=f"-{metrics['low_stock_count']}" if metrics['low_stock_count'] > 0 else None, delta_color="inverse")
    with col4:
        st.metric("Active Suppliers", metrics["total_suppliers"])

    st.markdown("---")

    # Low-Stock Quick View
    st.subheader("⚠️ Low-Stock Alerts & Warnings")
    low_df = get_low_stock_products()
    if not low_df.empty:
        st.warning(f"There are {len(low_df)} product(s) at or below minimum stock level!")
        st.dataframe(low_df, use_container_width=True, hide_index=True)
    else:
        st.success("All product stock levels are currently healthy.")

    st.markdown("---")

    # Recent Stock Movements
    st.subheader("🔄 Recent Stock Movements")
    recent_df = get_recent_movements()
    if not recent_df.empty:
        st.dataframe(recent_df, use_container_width=True, hide_index=True)
    else:
        st.info("No stock movements recorded yet.")


def render_reports_tab():
    """Renders the Reporting and Export tab."""
    st.subheader("📈 Inventory & Stock Movement Reports")
    
    report_type = st.selectbox(
        "Select Report Type",
        ["Current Inventory Status", "Low-Stock Report", "Stock Movement History"]
    )

    if report_type == "Stock Movement History":
        col1, col2 = st.columns(2)
        with col1:
            start_date = st.date_input("Start Date")
        with col2:
            end_date = st.date_input("End Date")
        df = get_stock_movement_history(start_date, end_date)
    elif report_type == "Low-Stock Report":
        df = get_low_stock_products()
    else:
        df = get_all_inventory()

    st.markdown(f"### Preview: {report_type}")
    if df.empty:
        st.info("No records found for the selected report criteria.")
    else:
        st.dataframe(df, use_container_width=True, hide_index=True)

        st.markdown("### Export Options")
        col1, col2 = st.columns(2)

        # CSV Export
        csv_data = df.to_csv(index=False).encode('utf-8')
        with col1:
            st.download_button(
                label="📥 Download as CSV",
                data=csv_data,
                file_name=f"{report_type.lower().replace(' ', '_')}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv",
                mime="text/csv"
            )

        # PDF Export
        pdf_data = generate_pdf_report(report_type, df)
        with col2:
            st.download_button(
                label="📄 Download as PDF",
                data=pdf_data,
                file_name=f"{report_type.lower().replace(' ', '_')}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.pdf",
                mime="application/pdf"
            )


def render_dashboard_reporting_module():
    """Main entry point for Dashboard & Reporting module in Streamlit."""
    tab1, tab2 = st.tabs(["Dashboard", "Reports & Exports"])
    
    with tab1:
        render_dashboard_tab()
        
    with tab2:
        render_reports_tab()
