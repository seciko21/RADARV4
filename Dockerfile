# Usa una imagen oficial de Python como base
FROM python:3.9-slim

# Establece el directorio de trabajo en el contenedor
WORKDIR /app

# Instala las dependencias del sistema operativo necesarias para OpenCV
RUN apt-get update && apt-get install -y --no-install-recommends \
    libgl1 \
    libsm6 \
    libxext6 \
    libxrender1 \
    libglib2.0-0 && \
    rm -rf /var/lib/apt/lists/*

# Copia los archivos de requisitos al contenedor
COPY requirements.txt .

# Instala los paquetes de Python
RUN pip install --no-cache-dir -r requirements.txt

# Copia el resto del código de la aplicación (app.py y la carpeta templates)
COPY . .

# Expone el puerto 5000 para el servidor web
EXPOSE 5000

# Comando para ejecutar la aplicación cuando el contenedor se inicie
CMD ["python", "app.py"]