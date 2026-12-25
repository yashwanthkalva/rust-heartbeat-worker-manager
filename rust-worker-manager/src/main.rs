//! Worker Manager: starts worker pods, and deletes a worker when its lease runs out.
//!
//! POST /start?app=<name>         start a worker and return its name, which is also its ticket
//! POST /refresh?ticket=<worker>  "I still need it": reset the worker's timer
//! GET  /workers                  the seconds left for each worker, for the web page
//!
//! Usage: rust-worker-manager TTL PORT   (outside Kubernetes it only pretends to run workers)

mod leases;

use std::collections::HashMap;
use std::error::Error;
use std::sync::{Arc, Mutex};
use std::time::{Duration, SystemTime, UNIX_EPOCH};

use axum::extract::{Query, State};
use axum::http::StatusCode;
use axum::routing::{get, post};
use axum::{Json, Router};
use k8s_openapi::api::core::v1::Pod;
use kube::api::{DeleteParams, PostParams};
use kube::{Api, Client, Config};
use leases::Leases;
use serde_json::json;

struct Manager {
    leases: Mutex<Leases>,
    /// None outside Kubernetes.
    pods: Option<Api<Pod>>,
}

type Params = Query<HashMap<String, String>>;

#[tokio::main]
async fn main() -> Result<(), Box<dyn Error>> {
    let mut args = std::env::args().skip(1);
    let ttl: f64 = args.next().ok_or("missing TTL")?.parse()?;
    let port: u16 = args.next().ok_or("missing PORT")?.parse()?;

    // Only ever use the cluster we run in, never the one in your kubectl settings.
    let pods = if std::env::var_os("KUBERNETES_SERVICE_HOST").is_some() {
        Some(Api::default_namespaced(Client::try_from(
            Config::incluster()?,
        )?))
    } else {
        None
    };
    let leases = Mutex::new(Leases::new(Duration::try_from_secs_f64(ttl)?));
    let manager = Arc::new(Manager { leases, pods });
    tokio::spawn(delete_expired_workers(manager.clone()));

    let app = Router::new()
        .route("/start", post(start))
        .route("/refresh", post(refresh))
        .route("/workers", get(workers))
        .with_state(manager);
    let listener = tokio::net::TcpListener::bind(("0.0.0.0", port)).await?;
    println!("listening on {}", listener.local_addr()?.port());
    axum::serve(listener, app).await?;
    Ok(())
}

async fn start(
    State(manager): State<Arc<Manager>>,
    Query(params): Params,
) -> Result<String, (StatusCode, String)> {
    let app = params
        .get("app")
        .ok_or((StatusCode::BAD_REQUEST, "missing app".into()))?;
    let name = create_worker(&manager, app)
        .await
        .map_err(|error| (StatusCode::SERVICE_UNAVAILABLE, error.to_string()))?;
    manager.leases.lock().unwrap().renew(name.clone());
    println!("started {name}");
    Ok(name)
}

async fn refresh(State(manager): State<Arc<Manager>>, Query(params): Params) -> StatusCode {
    let Some(ticket) = params.get("ticket") else {
        return StatusCode::BAD_REQUEST;
    };
    if manager.leases.lock().unwrap().renew(ticket.clone()) {
        StatusCode::OK
    } else {
        StatusCode::GONE
    }
}

async fn workers(State(manager): State<Arc<Manager>>) -> Json<HashMap<String, f64>> {
    Json(manager.leases.lock().unwrap().seconds_left())
}

async fn create_worker(manager: &Manager, app: &str) -> Result<String, Box<dyn Error>> {
    let now = SystemTime::now().duration_since(UNIX_EPOCH)?.as_millis();
    let name = format!("worker-{app}-{now}");
    if let Some(pods) = &manager.pods {
        let pod: Pod = serde_json::from_value(json!({
            "metadata": {"name": name, "labels": {"app": "worker"}},
            "spec": {
                "restartPolicy": "Never",
                "terminationGracePeriodSeconds": 1,
                "automountServiceAccountToken": false,
                "containers": [{
                    "name": "main",
                    "image": "rust-heartbeat-demo:1",
                    "imagePullPolicy": "Never",
                    "command": ["python", "worker.py"],
                }],
            },
        }))?;
        pods.create(&PostParams::default(), &pod).await?;
    }
    Ok(name)
}

async fn delete_expired_workers(manager: Arc<Manager>) {
    loop {
        let expired = manager.leases.lock().unwrap().take_expired();
        for worker in expired {
            println!("lease expired, deleting {worker}");
            if let Some(pods) = manager.pods.clone() {
                tokio::spawn(delete_worker(pods, worker));
            }
        }
        tokio::time::sleep(Duration::from_millis(100)).await;
    }
}

/// Keep trying until the pod is gone, so that a failed request can't leave a worker behind.
async fn delete_worker(pods: Api<Pod>, worker: String) {
    while let Err(error) = pods.delete(&worker, &DeleteParams::default()).await {
        if matches!(&error, kube::Error::Api(status) if status.code == 404) {
            return; // already gone
        }
        println!("could not delete {worker}, trying again: {error}");
        tokio::time::sleep(Duration::from_secs(1)).await;
    }
}
