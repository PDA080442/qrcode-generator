FROM nginx:1.27-alpine

COPY render-nginx.sh entrypoint.sh /opt/qr/
RUN chmod +x /opt/qr/render-nginx.sh /opt/qr/entrypoint.sh

EXPOSE 80 443
ENTRYPOINT ["/opt/qr/entrypoint.sh"]
