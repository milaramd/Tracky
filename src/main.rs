use std::{env, io::IsTerminal, net::SocketAddr};

use anyhow::Context;
use e46::{
    accounts::{self, Settings, cli},
    app,
    config::{self, Config},
};
use tokio::{
    net::TcpListener,
    signal::unix::{SignalKind, signal},
};
use tracing::info;

#[tokio::main]
async fn main() -> anyhow::Result<()> {
    let args: Vec<String> = env::args().skip(1).collect();
    if !args.is_empty() {
        return cli::run(&args, &config::data_dir()?);
    }
    tracing_subscriber::fmt()
        .with_ansi(std::io::stdout().is_terminal())
        .init();

    let config = Config::from_env()?;
    let bind = config.bind;
    let (router, setup_code) = match Settings::from_env()? {
        Some(settings) => accounts::build(config, settings)?,
        None => {
            config.check_exposure()?;
            (app::build(config)?, None)
        }
    };

    let listener = TcpListener::bind(bind)
        .await
        .with_context(|| format!("cannot listen on {bind}"))?;
    info!("listening on http://{}", listener.local_addr()?);
    if let Some(code) = setup_code {
        info!("there is no account yet: open /setup and enter the code {code}");
    }

    let mut terminate = signal(SignalKind::terminate())?;
    axum::serve(
        listener,
        router.into_make_service_with_connect_info::<SocketAddr>(),
    )
    .with_graceful_shutdown(async move {
        tokio::select! {
            _ = tokio::signal::ctrl_c() => {}
            _ = terminate.recv() => {}
        }
        info!("shutting down");
    })
    .await?;
    Ok(())
}
