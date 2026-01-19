# Sistema de Carga de PDFs a S3

Aplicación Streamlit para cargar documentos PDF a Amazon S3 y registrar las cargas en DynamoDB.

## 🚀 Características

- Carga de archivos PDF a S3 en la carpeta `/inputs`
- Registro automático de cargas en DynamoDB
- Interfaz web intuitiva con Streamlit
- Historial de cargas recientes
- Infraestructura como código con CloudFormation

## 📋 Requisitos

- Python 3.8+
- Cuenta de AWS
- AWS CLI configurado

## 🛠️ Instalación

1. Clonar el repositorio o crear el proyecto

2. Instalar dependencias:
```bash
pip install -r requirements.txt
```

3. Copiar el archivo de ejemplo de variables de entorno:
```bash
cp .env.example .env
```

## ☁️ Despliegue de Infraestructura

### Opción 1: AWS Console

1. Ir a CloudFormation en AWS Console
2. Crear nuevo stack
3. Subir el archivo `cloudformation-template.yaml`
4. Seguir el asistente de creación

### Opción 2: AWS CLI

```bash
aws cloudformation create-stack \
  --stack-name pdf-upload-stack \
  --template-body file://cloudformation-template.yaml \
  --parameters ParameterKey=BucketName,ParameterValue=mi-bucket-pdfs \
               ParameterKey=TableName,ParameterValue=pdf-uploads \
  --capabilities CAPABILITY_NAMED_IAM
```

### Obtener las credenciales

Después del despliegue, obtener los outputs:

```bash
aws cloudformation describe-stacks \
  --stack-name pdf-upload-stack \
  --query 'Stacks[0].Outputs'
```

## ⚙️ Configuración

Editar el archivo `.env` con los valores obtenidos de CloudFormation:

```env
AWS_REGION=us-east-1
S3_BUCKET_NAME=pdf-upload-bucket-123456789012
DYNAMODB_TABLE_NAME=pdf-uploads
AWS_ACCESS_KEY_ID=tu-access-key
AWS_SECRET_ACCESS_KEY=tu-secret-key
```

## 🏃 Ejecución

Iniciar la aplicación:

```bash
streamlit run app.py
```

La aplicación estará disponible en `http://localhost:8501`

## 📦 Estructura del Proyecto

```
.
├── app.py                          # Aplicación principal Streamlit
├── requirements.txt                # Dependencias Python
├── cloudformation-template.yaml    # Template de infraestructura
├── .env.example                    # Ejemplo de variables de entorno
├── .gitignore                      # Archivos ignorados por git
└── README.md                       # Este archivo
```

## 🗄️ Estructura de DynamoDB

La tabla almacena los siguientes campos:

- `upload_id` (String, Hash Key): ID único de la carga
- `upload_timestamp` (String, Range Key): Timestamp de la carga
- `filename` (String): Nombre del archivo
- `s3_key` (String): Ruta completa en S3
- `file_size_bytes` (Number): Tamaño del archivo en bytes
- `bucket_name` (String): Nombre del bucket
- `status` (String): Estado de la carga

## 🔒 Seguridad

- El bucket S3 tiene encriptación habilitada (AES256)
- Acceso público bloqueado
- Versionado habilitado
- Usuario IAM con permisos mínimos necesarios

## 🧹 Limpieza

Para eliminar toda la infraestructura:

```bash
# Primero vaciar el bucket S3
aws s3 rm s3://pdf-upload-bucket-123456789012 --recursive

# Luego eliminar el stack
aws cloudformation delete-stack --stack-name pdf-upload-stack
```

## 📝 Notas

- Los archivos se guardan en la carpeta `/inputs` dentro del bucket
- La tabla DynamoDB usa modo de facturación PAY_PER_REQUEST
- Las credenciales deben guardarse de forma segura (usar AWS Secrets Manager en producción)

## 🤝 Contribuciones

Las contribuciones son bienvenidas. Por favor, abre un issue o pull request.
