#!/bin/bash

# Script para desplegar o actualizar la infraestructura en AWS

STACK_NAME="demo-quicksuite-stack"
BUCKET_NAME="demo-quicksuite-bucket"
TABLE_NAME="demo_quicksuite_pdf_uploads"

echo "🚀 Desplegando infraestructura en AWS..."

# Verificar si el stack existe
aws cloudformation describe-stacks --stack-name $STACK_NAME &> /dev/null
STACK_EXISTS=$?

if [ $STACK_EXISTS -eq 0 ]; then
    echo "📦 Stack existente detectado. Actualizando..."
    
    # Actualizar el stack
    aws cloudformation update-stack \
      --stack-name $STACK_NAME \
      --template-body file://cloudformation-template.yaml \
      --parameters \
        ParameterKey=BucketName,ParameterValue=$BUCKET_NAME \
        ParameterKey=TableName,ParameterValue=$TABLE_NAME \
      --capabilities CAPABILITY_NAMED_IAM
    
    UPDATE_STATUS=$?
    
    if [ $UPDATE_STATUS -eq 0 ]; then
        echo "⏳ Esperando a que la actualización se complete..."
        aws cloudformation wait stack-update-complete --stack-name $STACK_NAME
        
        if [ $? -eq 0 ]; then
            echo "✅ Stack actualizado exitosamente!"
        else
            echo "❌ Error al actualizar el stack"
            exit 1
        fi
    else
        # Verificar si no hay cambios
        aws cloudformation describe-stacks --stack-name $STACK_NAME &> /dev/null
        if [ $? -eq 0 ]; then
            echo "ℹ️  No hay cambios para actualizar en el stack"
        else
            echo "❌ Error al actualizar el stack"
            exit 1
        fi
    fi
else
    echo "📦 Creando nuevo stack..."
    
    # Crear el stack
    aws cloudformation create-stack \
      --stack-name $STACK_NAME \
      --template-body file://cloudformation-template.yaml \
      --parameters \
        ParameterKey=BucketName,ParameterValue=$BUCKET_NAME \
        ParameterKey=TableName,ParameterValue=$TABLE_NAME \
      --capabilities CAPABILITY_NAMED_IAM
    
    if [ $? -eq 0 ]; then
        echo "⏳ Esperando a que el stack se complete..."
        aws cloudformation wait stack-create-complete --stack-name $STACK_NAME
        
        if [ $? -eq 0 ]; then
            echo "✅ Stack creado exitosamente!"
        else
            echo "❌ Error al crear el stack"
            exit 1
        fi
    else
        echo "❌ Error al iniciar la creación del stack"
        exit 1
    fi
fi

echo ""
echo "📋 Outputs del stack:"
aws cloudformation describe-stacks \
  --stack-name $STACK_NAME \
  --query 'Stacks[0].Outputs[*].[OutputKey,OutputValue]' \
  --output table

echo ""
echo "⚠️  IMPORTANTE: Si es la primera vez, guarda el AccessKeyId y SecretAccessKey en tu archivo .env"
