import streamlit as st
import boto3
from datetime import datetime
import uuid
import os
from dotenv import load_dotenv
from botocore.exceptions import ClientError

# Cargar variables de entorno
load_dotenv()

# Configuracion AWS
AWS_REGION = os.getenv('AWS_REGION', 'us-east-1')
S3_BUCKET_NAME = os.getenv('S3_BUCKET_NAME')
DYNAMODB_TABLE_NAME = os.getenv('DYNAMODB_TABLE_NAME', 'pdf-uploads')

# Inicializar clientes AWS
s3_client = boto3.client(
    's3',
    region_name=AWS_REGION,
    aws_access_key_id=os.getenv('AWS_ACCESS_KEY_ID'),
    aws_secret_access_key=os.getenv('AWS_SECRET_ACCESS_KEY')
)

dynamodb = boto3.resource(
    'dynamodb',
    region_name=AWS_REGION,
    aws_access_key_id=os.getenv('AWS_ACCESS_KEY_ID'),
    aws_secret_access_key=os.getenv('AWS_SECRET_ACCESS_KEY')
)


def upload_to_s3(file, filename, upload_id):
    """Sube un archivo a S3 en la carpeta /inputs con el nombre basado en el upload_id"""
    try:
        # Resetear el puntero del archivo al inicio (importante para archivos múltiples)
        file.seek(0)
        
        # Obtener la extensión del archivo original
        file_extension = os.path.splitext(filename)[1]
        # Crear el nuevo nombre usando el upload_id
        new_filename = f"{upload_id}{file_extension}"
        s3_key = f"inputs/{new_filename}"
        
        s3_client.upload_fileobj(
            file,
            S3_BUCKET_NAME,
            s3_key,
            ExtraArgs={'ContentType': 'application/pdf'}
        )
        return s3_key, new_filename, True, None
    except ClientError as e:
        return None, None, False, str(e)


def save_to_dynamodb(upload_id, original_filename, renamed_filename, s3_key, file_size):
    """Guarda el registro de carga en DynamoDB"""
    try:
        table = dynamodb.Table(DYNAMODB_TABLE_NAME)
        timestamp = datetime.now().isoformat()
        
        item = {
            'upload_id': upload_id,
            'upload_timestamp': timestamp,
            'original_filename': original_filename,
            'filename': renamed_filename,
            's3_key': s3_key,
            'file_size_bytes': file_size,
            'bucket_name': S3_BUCKET_NAME,
            'status': 'uploaded'
        }
        
        table.put_item(Item=item)
        return True, None
    except ClientError as e:
        return False, str(e)


def add_tags_to_s3_object(s3_key, upload_id, original_filename, renamed_filename):
    """Agrega tags al objeto en S3"""
    try:
        s3_client.put_object_tagging(
            Bucket=S3_BUCKET_NAME,
            Key=s3_key,
            Tagging={
                'TagSet': [
                    {
                        'Key': 'upload_id',
                        'Value': upload_id
                    },
                    {
                        'Key': 'original_filename',
                        'Value': original_filename
                    },
                    {
                        'Key': 'renamed_filename',
                        'Value': renamed_filename
                    },
                    {
                        'Key': 'upload_date',
                        'Value': datetime.now().strftime('%Y-%m-%d')
                    }
                ]
            }
        )
        return True, None
    except ClientError as e:
        return False, str(e)


def get_recent_uploads(limit=10):
    """Obtiene los ultimos registros de carga"""
    try:
        table = dynamodb.Table(DYNAMODB_TABLE_NAME)
        response = table.scan(Limit=limit)
        items = response.get('Items', [])
        # Ordenar por timestamp descendente
        items.sort(key=lambda x: x.get('upload_timestamp', ''), reverse=True)
        return items[:limit]
    except ClientError as e:
        st.error(f"Error al obtener registros: {str(e)}")
        return []


def clear_dynamodb_table():
    """Elimina todos los registros de la tabla DynamoDB"""
    try:
        table = dynamodb.Table(DYNAMODB_TABLE_NAME)
        
        # Obtener todos los elementos
        response = table.scan()
        items = response.get('Items', [])
        
        # Continuar escaneando si hay más elementos
        while 'LastEvaluatedKey' in response:
            response = table.scan(ExclusiveStartKey=response['LastEvaluatedKey'])
            items.extend(response.get('Items', []))
        
        # Eliminar cada elemento
        deleted_count = 0
        for item in items:
            table.delete_item(
                Key={'upload_id': item['upload_id']}
            )
            deleted_count += 1
        
        return True, deleted_count, None
    except ClientError as e:
        return False, 0, str(e)


# Configuracion de la pagina
st.set_page_config(
    page_title="Carga de PDFs a S3",
    page_icon="📄",
    layout="wide"
)

# Titulo principal
st.title("📄 Sistema de Carga de Documentos PDF")
st.markdown("---")

# Verificar configuracion
if not S3_BUCKET_NAME:
    st.error("⚠️ Error: S3_BUCKET_NAME no esta configurado en las variables de entorno")
    st.stop()

# Sidebar con informacion
with st.sidebar:
    st.header("ℹ️ Informacion")
    st.info(f"""
    **Bucket S3:** {S3_BUCKET_NAME}
    
    **Tabla DynamoDB:** {DYNAMODB_TABLE_NAME}
    
    **Region:** {AWS_REGION}
    """)
    
    st.markdown("---")
    st.markdown("### 📋 Instrucciones")
    st.markdown("""
    1. Selecciona un archivo PDF
    2. Haz clic en 'Cargar PDF'
    3. El archivo se guardara en S3
    4. Se registrara en DynamoDB
    """)

# Seccion principal - Carga de archivo
col1, col2 = st.columns([2, 1])

with col1:
    st.header("📤 Cargar Documentos")
    
    uploaded_files = st.file_uploader(
        "Selecciona uno o más archivos PDF",
        type=['pdf'],
        help="Solo se permiten archivos PDF",
        accept_multiple_files=True
    )
    
    if uploaded_files:
        # Mostrar información de los archivos seleccionados
        st.success(f"✅ {len(uploaded_files)} archivo(s) seleccionado(s)")
        
        # Mostrar lista de archivos
        for i, file in enumerate(uploaded_files, 1):
            st.info(f"📄 {i}. **{file.name}** - {file.size / 1024:.2f} KB")
        
        # Calcular tamaño total
        total_size = sum(file.size for file in uploaded_files)
        st.info(f"📊 Tamaño total: {total_size / 1024:.2f} KB")
        
        # Boton de carga
        if st.button("🚀 Cargar PDFs a S3", type="primary", use_container_width=True):
            # Crear contenedores para mostrar progreso
            progress_bar = st.progress(0)
            status_container = st.container()
            
            successful_uploads = 0
            failed_uploads = 0
            
            for i, uploaded_file in enumerate(uploaded_files):
                # Actualizar barra de progreso
                progress = (i + 1) / len(uploaded_files)
                progress_bar.progress(progress)
                
                with status_container:
                    st.write(f"🔄 Procesando: **{uploaded_file.name}**")
                
                # Generar ID unico para cada archivo
                upload_id = str(uuid.uuid4())
                
                # Subir a S3 con el nombre basado en el upload_id
                s3_key, renamed_filename, success_s3, error_s3 = upload_to_s3(
                    uploaded_file, 
                    uploaded_file.name, 
                    upload_id
                )
                
                if success_s3:
                    with status_container:
                        st.success(f"✅ **{uploaded_file.name}** subido como: `{renamed_filename}`")
                    
                    # Guardar en DynamoDB
                    success_db, error_db = save_to_dynamodb(
                        upload_id,
                        uploaded_file.name,  # nombre original
                        renamed_filename,    # nombre renombrado
                        s3_key,
                        uploaded_file.size
                    )
                    
                    if success_db:
                        with status_container:
                            st.success(f"✅ **{uploaded_file.name}** registrado en DynamoDB")
                        
                        # Agregar tags al objeto en S3
                        success_tags, error_tags = add_tags_to_s3_object(
                            s3_key,
                            upload_id,
                            uploaded_file.name,  # nombre original
                            renamed_filename     # nombre renombrado
                        )
                        
                        if success_tags:
                            with status_container:
                                st.success(f"✅ **{uploaded_file.name}** - Tags agregados")
                            successful_uploads += 1
                        else:
                            with status_container:
                                st.warning(f"⚠️ **{uploaded_file.name}** - Error al agregar tags: {error_tags}")
                            successful_uploads += 1  # Aún cuenta como exitoso
                    else:
                        with status_container:
                            st.error(f"❌ **{uploaded_file.name}** - Error en DynamoDB: {error_db}")
                        failed_uploads += 1
                else:
                    with status_container:
                        st.error(f"❌ **{uploaded_file.name}** - Error en S3: {error_s3}")
                    failed_uploads += 1
            
            # Mostrar resumen final
            progress_bar.progress(1.0)
            
            with status_container:
                st.markdown("---")
                if successful_uploads > 0 and failed_uploads == 0:
                    st.success(f"🎉 **Proceso completado exitosamente!**")
                    st.success(f"✅ {successful_uploads} archivo(s) cargado(s) correctamente")
                elif successful_uploads > 0 and failed_uploads > 0:
                    st.warning(f"⚠️ **Proceso completado con errores**")
                    st.success(f"✅ {successful_uploads} archivo(s) cargado(s) correctamente")
                    st.error(f"❌ {failed_uploads} archivo(s) fallaron")
                else:
                    st.error(f"❌ **Todos los archivos fallaron**")
                    st.error(f"❌ {failed_uploads} archivo(s) fallaron")

with col2:
    st.header("📊 Estadisticas")
    recent_uploads = get_recent_uploads(limit=5)
    
    if recent_uploads:
        total_size = sum(item.get('file_size_bytes', 0) for item in recent_uploads)
        st.metric("Total archivos recientes", len(recent_uploads))
        st.metric("Tamaño total", f"{total_size / 1024:.2f} KB")
    else:
        st.info("No hay cargas recientes")

# Seccion de historial
st.markdown("---")
st.header("📜 Historial de Cargas")

# Botones de control del historial
col_hist1, col_hist2, col_hist3 = st.columns([1, 1, 2])

with col_hist1:
    if st.button("🔄 Actualizar historial"):
        st.rerun()

with col_hist2:
    if st.button("🗑️ Limpiar Base de Datos", type="secondary"):
        # Mostrar confirmación
        if 'confirm_clear' not in st.session_state:
            st.session_state.confirm_clear = False
        
        if not st.session_state.confirm_clear:
            st.session_state.confirm_clear = True
            st.rerun()

# Confirmación para limpiar base de datos
if st.session_state.get('confirm_clear', False):
    st.warning("⚠️ **¿Estás seguro de que quieres eliminar TODOS los registros de la base de datos?**")
    st.markdown("Esta acción **NO SE PUEDE DESHACER** y eliminará todos los registros de DynamoDB.")
    
    col_confirm1, col_confirm2, col_confirm3 = st.columns([1, 1, 2])
    
    with col_confirm1:
        if st.button("✅ Sí, eliminar todo", type="primary"):
            with st.spinner("Eliminando registros..."):
                success, deleted_count, error = clear_dynamodb_table()
                
                if success:
                    st.success(f"✅ Se eliminaron {deleted_count} registros de la base de datos")
                else:
                    st.error(f"❌ Error al limpiar la base de datos: {error}")
                
                # Resetear el estado de confirmación
                st.session_state.confirm_clear = False
                st.rerun()
    
    with col_confirm2:
        if st.button("❌ Cancelar"):
            st.session_state.confirm_clear = False
            st.rerun()

recent_uploads = get_recent_uploads(limit=10)

if recent_uploads:
    for item in recent_uploads:
        # Mostrar el nombre original si existe, sino el filename
        display_name = item.get('original_filename', item.get('filename', 'Sin nombre'))
        status = item.get('status', 'unknown')
        
        # Definir colores y iconos basados en el estado
        status_config = {
            'uploaded': {'color': '#28a745', 'icon': '✅', 'bg_color': '#d4edda'},
            'processing': {'color': '#ffc107', 'icon': '⏳', 'bg_color': '#fff3cd'},
            'processed': {'color': '#17a2b8', 'icon': '🎉', 'bg_color': '#d1ecf1'},
            'completed': {'color': '#17a2b8', 'icon': '🎉', 'bg_color': '#d1ecf1'},
            'error': {'color': '#dc3545', 'icon': '❌', 'bg_color': '#f8d7da'},
            'failed': {'color': '#dc3545', 'icon': '💥', 'bg_color': '#f8d7da'},
            'unknown': {'color': '#6c757d', 'icon': '❓', 'bg_color': '#e2e3e5'}
        }
        
        config = status_config.get(status, status_config['unknown'])
        
        # Crear el título con color y estilo
        title_html = f"""
        <div style='
            background-color: {config['bg_color']}; 
            padding: 8px 12px; 
            border-radius: 5px; 
            border-left: 4px solid {config['color']};
            margin-bottom: 5px;
        '>
            <span style='color: {config['color']}; font-weight: bold;'>
                {config['icon']} {display_name}
            </span>
            <span style='color: #666; font-size: 0.9em; margin-left: 10px;'>
                {item.get('upload_timestamp', '')[:19]}
            </span>
            <span style='
                background-color: {config['color']}; 
                color: white; 
                padding: 2px 8px; 
                border-radius: 12px; 
                font-size: 0.8em; 
                margin-left: 10px;
                text-transform: uppercase;
            '>
                {status}
            </span>
        </div>
        """
        
        # Mostrar información adicional si hay output_s3_key
        output_s3_key = item.get('output_s3_key')
        if output_s3_key and status == 'processed':
            # Mostrar título principal
            st.markdown(title_html, unsafe_allow_html=True)
            
            # Mostrar información de output por separado
            # output_info_html = f"""
            # <div style='
            #     background-color: #f8f9fa; 
            #     padding: 6px 12px; 
            #     border-radius: 3px; 
            #     margin-bottom: 5px;
            #     border-left: 2px solid #17a2b8;
            # '>
            #     <span style='color: #17a2b8; font-size: 0.85em;'>
            #         📤 Output: {output_s3_key}
            #     </span>
            # </div>
            # """
            # st.markdown(output_info_html, unsafe_allow_html=True)
        else:
            st.markdown(title_html, unsafe_allow_html=True)
        
        with st.expander("Ver detalles", expanded=False):
            col_a, col_b = st.columns(2)
            with col_a:
                st.write(f"**ID:** `{item.get('upload_id', 'N/A')}`")
                st.write(f"**Archivo original:** {item.get('original_filename', item.get('filename', 'N/A'))}")
                st.write(f"**Archivo renombrado:** {item.get('filename', 'N/A')}")
                st.write(f"**Tamaño:** {item.get('file_size_bytes', 0) / 1024:.2f} KB")
            with col_b:
                st.write(f"**Ruta S3 (Input):** `{item.get('s3_key', 'N/A')}`")
                
                # Mostrar ruta de output si existe y el archivo está procesado
                output_s3_key = item.get('output_s3_key')
                if output_s3_key and status == 'processed':
                    st.write(f"**Ruta S3 (Output):** `{output_s3_key}`")
                
                st.write(f"**Bucket:** {item.get('bucket_name', 'N/A')}")
                st.write(f"**Estado:** {item.get('status', 'N/A')}")
else:
    st.info("No hay registros de cargas en el historial")

# Footer
st.markdown("---")
st.markdown(
    "<div style='text-align: center; color: gray;'>Sistema de Carga de PDFs v1.0</div>",
    unsafe_allow_html=True
)
