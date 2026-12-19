FROM nginx:1.27-alpine

# Remove default Nginx site config
RUN rm -f /etc/nginx/conf.d/default.conf

# Copy InvoiceGuard Nginx reverse-proxy configuration
COPY nginx.conf /etc/nginx/conf.d/default.conf

# Copy static frontend application files
COPY index.html login.html dashboard.html suppliers.html add-supplier.html \
     invoices.html add-invoice.html invoice-details.html approvals.html \
     reports.html users.html audit-logs.html /usr/share/nginx/html/
COPY css/ /usr/share/nginx/html/css/
COPY js/ /usr/share/nginx/html/js/
COPY assets/ /usr/share/nginx/html/assets/

EXPOSE 80

HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD wget -q -O /dev/null http://127.0.0.1/ || exit 1

CMD ["nginx", "-g", "daemon off;"]
