#!/bin/bash

# Script para configurar la notificación S3 que invoca el Lambda

STACK_NAME="demo-quicksuite-stack"

echo "🔧 Configurando notificación S3 para Lambda..."

# Obtener información del stack
BUCKET_NAME=$(aws cloudformation describe-stacks --stack-name $STACK_NAME --query 'Stacks[0].Outputs[?OutputKey==`BucketName`].OutputValue' --output text)
LAMBDA_ARN=$(aws cloudformation describe-stacks --stack-name $STACK_NAME --query 'Stacks[0].Outputs[?OutputKey==`ProcessPDFLambdaArn`].OutputValue' --output text)

echo "📦 Bucket: $BUCKET_NAME"
echo "⚡ Lambda ARN: $LAMBDA_ARN"

# Crear configuración de notificación
cat > notification-config.json << EOF
{
    "LambdaFunctionConfigurations": [
        {
            "Id": "ProcessPDFNotification",
            "LambdaFunctionArn": "$LAMBDA_ARN",
            "Events": [
                "s3:ObjectCreated:*"
            ],
            "Filter": {
                "Key": {
                    "FilterRules": [
                        {
                            "Name": "prefix",
                            "Value": "outputs/"
                        },
                        {
                            "Name": "suffix",
                            "Value": ".pdf"
                        }
                    ]
                }
            }
        }
    ]
}
EOF

# Aplicar la configuración de notificación
echo "📡 Configurando notificación S3..."
aws s3api put-bucket-notification-configuration \
    --bucket $BUCKET_NAME \
    --notification-configuration file://notification-config.json

if [ $? -eq 0 ]; then
    echo "✅ Notificación S3 configurada exitosamente!"
    echo "🎯 El Lambda se ejecutará cuando se creen archivos PDF en outputs/"
else
    echo "❌ Error al configurar la notificación S3"
    exit 1
fi

# Limpiar archivo temporal
rm notification-config.json

echo ""
echo "🧪 Para probar:"
echo "1. Sube un archivo PDF a la carpeta outputs/ del bucket"
echo "2. Verifica los logs del Lambda en CloudWatch"
echo "3. Comprueba que el registro en DynamoDB se actualice a 'processed'"
