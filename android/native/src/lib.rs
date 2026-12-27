//! Runs the web server inside the Android app. Called once per process, from `Server.java`.

use std::{
    net::{Ipv4Addr, SocketAddr},
    sync::Mutex,
};

use e46::{
    app,
    config::{Config, EbayConfig},
};
use jni::{
    JNIEnv,
    objects::{JClass, JString},
    sys::jint,
};
use tokio::{net::TcpListener, runtime::Runtime};

/// Keeps the server alive for as long as the process runs.
static RUNTIME: Mutex<Option<Runtime>> = Mutex::new(None);

#[unsafe(no_mangle)]
pub extern "system" fn Java_dev_marcel_e46_Server_nativeStart(
    mut env: JNIEnv,
    _class: JClass,
    data_dir: JString,
    password: JString,
) -> jint {
    match start(&mut env, &data_dir, &password) {
        Ok(port) => jint::from(port),
        Err(err) => {
            // If throwing fails there is already a Java exception pending.
            let _ = env.throw_new("java/io/IOException", format!("{err:#}"));
            0
        }
    }
}

fn start(env: &mut JNIEnv, data_dir: &JString, password: &JString) -> anyhow::Result<u16> {
    let data_dir: String = env.get_string(data_dir)?.into();
    let password: String = env.get_string(password)?.into();
    let config = Config {
        // Port 0: the system picks a free one.
        bind: SocketAddr::from((Ipv4Addr::LOCALHOST, 0)),
        data_dir: data_dir.into(),
        password: Some(password),
        secure_cookie: false,
        allow_open: false,
        ebay: EbayConfig::default(),
    };

    let runtime = Runtime::new()?;
    let listener = runtime.block_on(TcpListener::bind(config.bind))?;
    let port = listener.local_addr()?.port();
    let service = app::build(config)?.into_make_service_with_connect_info::<SocketAddr>();
    runtime.spawn(async move { axum::serve(listener, service).await });
    *RUNTIME.lock().unwrap_or_else(|e| e.into_inner()) = Some(runtime);
    Ok(port)
}
