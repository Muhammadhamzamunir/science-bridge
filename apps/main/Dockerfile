# Use official Node.js image as the base
FROM --platform=linux/amd64 node:20-alpine AS builder

# Set working directory inside container
WORKDIR /app

# Copy package.json and package-lock.json (if exists)
COPY package*.json ./

# Install dependencies
RUN npm install

# Copy the rest of the source code
COPY . .

# Build TypeScript code
RUN npm run build

RUN cp -r src/templates dist/templates

# ---------------------
# Production image
# ---------------------
FROM node:20-alpine

WORKDIR /app

# Copy only necessary files from builder
COPY --from=builder /app/package*.json ./
COPY --from=builder /app/dist ./dist
COPY --from=builder /app/node_modules ./node_modules

# Expose the app port
EXPOSE 3000

# Define environment variables if needed
ENV NODE_ENV=production

# Command to run the app
CMD ["node", "dist/index.js"]