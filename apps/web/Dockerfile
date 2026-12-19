# Next.js frontend for NEURA AI Agent Platform
# Purpose: Modern UI built with Next.js, TypeScript, and Tailwind

FROM node:20-alpine

WORKDIR /app

# Install dependencies
COPY package.json package-lock.json* ./
RUN npm ci --prefer-offline --no-audit --no-fund

# Copy application
COPY . .

# Build and run
EXPOSE 3000
CMD ["npm", "run", "dev"]