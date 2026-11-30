"""Browser-only administrator workflow; public rendering has no write credentials."""
from pathlib import Path
import os
import time

import streamlit as st

from . import cloud


def active():
    session=st.session_state.get('cloud_admin',{})
    return bool(session.get('token')) and time.time()<session.get('until',0)


def admin_client():
    if not active():raise cloud.CloudError('Administrator session expired. Sign in again.')
    client=cloud.Client(st.session_state.cloud_admin['token'])
    client.authorize(admin=True)
    return client


def login_form():
    st.caption('Sign in with your approved Supabase Auth administrator account. Session lasts up to 30 minutes.')
    with st.form('cloud_sign_in',clear_on_submit=True):
        email=st.text_input('Administrator email')
        password=st.text_input('Password',type='password')
        submitted=st.form_submit_button('Sign in')
    if submitted:
        try:
            client=cloud.Client();session=client.sign_in(email,password);client.authorize(admin=True)
            st.session_state.cloud_admin=session
            st.rerun()
        except cloud.CloudError as error:st.error(str(error))


def sign_out():
    session=st.session_state.pop('cloud_admin',{})
    st.session_state.pop('cloud_preview',None)
    if session.get('token'):
        try:cloud.Client(session['token']).request('POST','/auth/v1/logout?scope=local')
        except cloud.CloudError:pass


@st.cache_resource(ttl=1200,show_spinner=False)
def reader():
    email=os.getenv('ATLAS_CLOUD_READER_EMAIL','');password=os.getenv('ATLAS_CLOUD_READER_PASSWORD','')
    if not email or not password:raise cloud.CloudError('Configure the read-only storage account in Streamlit Secrets.')
    client=cloud.Client();client.sign_in(email,password);client.authorize()
    if client.role!='reader':raise cloud.CloudError('The server storage account must have reader-only access, not admin access.')
    return client


@st.cache_data(ttl=60,show_spinner=False)
def reader_root(repo):
    client=reader();client.authorize()
    revision=client.head()
    return str(cloud.materialize(Path(repo),client,revision)) if revision else None


def resolve_root(repo):
    if not cloud.enabled():return repo
    if os.getenv('ATLAS_RESEARCH_SNAPSHOT')=='1' and not (active() and st.session_state.get('cloud_preview')):
        return repo
    try:
        root=reader_root(str(repo))
        if root:
            st.session_state.cloud_last_root=root
            st.session_state.pop('cloud_read_warning',None)
            return Path(root)
        st.session_state.cloud_read_warning='No private release has been published. Showing the saved research snapshot.'
    except cloud.CloudError:
        st.session_state.cloud_read_warning='Cloud storage is unavailable. Showing the last available saved data; check its dates.'
    old=st.session_state.get('cloud_last_root')
    return Path(old) if old and (Path(old)/'.cloud_ready').exists() else repo


def remember_preview():
    st.session_state.cloud_preview=st.session_state.cloud_preview_widget


def controls(repo):
    from .cloud_operations import ACTIONS,execute
    st.subheader('Online data operations')
    st.caption('Private releases are saved to Supabase. Refreshes do not retrain models or edit annual/monthly news context.')
    try:
        client=admin_client();head=client.head()
    except cloud.CloudError as error:
        st.error(str(error));return
    st.write('Private release: '+(head or 'Not uploaded yet'))
    st.write('API keys configured: FinzData '+('✓' if os.getenv('FINZDATA_API_KEY') else '—')+
             ' · Groq '+('✓' if os.getenv('GROQ_API_KEY') else '—'))
    st.caption('These ticks mean the secrets exist. A successful refresh is the connection test; no secret values are shown.')
    if not head:
        st.info('Upload the approved ATLAS private setup ZIP once. It contains the existing archive and model, with no API keys.')
        upload=st.file_uploader('Private setup bundle',type=['zip'],key='cloud_bundle')
        if st.button('Validate and save private bundle',disabled=upload is None):
            try:
                with st.spinner('Verifying and saving private files…'):
                    result=execute(repo,client,'Initial private bundle',upload=upload.getvalue())
                reader_root.clear();st.session_state.cloud_operation_result=result;st.rerun()
            except cloud.CloudError as error:st.error(str(error))
            except Exception:st.error('Bundle upload failed. Previous release retained; check the bundle and storage configuration.')
    else:
        if os.getenv('ATLAS_RESEARCH_SNAPSHOT')=='1':
            st.session_state.cloud_preview_widget=st.session_state.get('cloud_preview',False)
            st.toggle('Preview saved cloud data in this session',key='cloud_preview_widget',on_change=remember_preview)
        else:st.caption('Saved cloud data is already enabled for all visitors; no preview switch is needed.')
        st.caption('Keep ATLAS_RESEARCH_SNAPSHOT="1" until the preview is checked. Setting it to "0" enables saved cloud data for all visitors.')
        use_ai=st.checkbox('Include Groq commentary for fundamentals/news',value=True)
        for row in [ACTIONS[:3],ACTIONS[3:]]:
            for col,action in zip(st.columns(3),row):
                with col:
                    if st.button(action,width='stretch'):
                        try:
                            with st.spinner(action+'… Please keep this tab open.'):
                                result=execute(repo,admin_client(),action,use_ai)
                            reader_root.clear();st.session_state.cloud_operation_result=result;st.rerun()
                        except cloud.CloudError as error:st.error(str(error))
                        except Exception:
                            st.error('Operation did not complete. The previous private release is retained. Check required data, reference coverage and source availability.')
        st.caption('Update market data → Generate forecast. Completed-session prices (including preliminary), verified session/expiry coverage and the approved model remain required. Missing inputs use the latest valid dated forecast. Generate forecast also prepares the monthly chart estimates.')
        if st.button('Check saved release and reader access'):
            try:
                reader.clear();reader_root.clear()
                path=reader_root(str(repo))
                if path:st.success('The read-only account can restore the saved private release.')
                else:st.warning('No release is available yet.')
            except cloud.CloudError as error:st.error(str(error))
    if st.session_state.get('cloud_operation_result'):
        st.markdown('**Last completed operation**');st.json(st.session_state.cloud_operation_result)
