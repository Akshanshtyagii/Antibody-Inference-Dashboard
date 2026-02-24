FROM node:20-alpine AS build

WORKDIR /app

RUN addgroup -S app && adduser -S appuser -G app

COPY package.json package-lock.json* ./

RUN npm install --omit=dev

COPY . .

RUN npm run build

FROM nginx:1.27-alpine AS runtime

WORKDIR /usr/share/nginx/html

RUN rm -rf ./* && \
    mkdir -p /var/cache/nginx/client_temp && \
    chmod 777 /var/cache/nginx/client_temp && \
    chown -R nginx:nginx /var/cache/nginx

COPY --from=build /app/dist ./

COPY <<EOF /etc/nginx/conf.d/default.conf
server {
    listen       80;
    server_name  _;

    root   /usr/share/nginx/html;
    index  index.html;

    location / {
        try_files \$uri /index.html;
    }

    # Proxy API requests to backend service on the Docker network.
    # This lets the browser call the same origin and avoids CORS/host issues.
    location /predict/ {
        proxy_pass http://backend:8000/predict/;
        proxy_set_header Host \$host;
        proxy_set_header X-Real-IP \$remote_addr;
        proxy_set_header X-Forwarded-For \$proxy_add_x_forwarded_for;
        proxy_http_version 1.1;
        proxy_set_header Connection "";
    }

    location /api/ {
        proxy_pass http://backend:8000/api/;
        proxy_set_header Host \$host;
        proxy_set_header X-Real-IP \$remote_addr;
        proxy_set_header X-Forwarded-For \$proxy_add_x_forwarded_for;
        proxy_http_version 1.1;
        proxy_set_header Connection "";
    }
}
EOF

EXPOSE 80

CMD ["nginx", "-g", "daemon off;"]

