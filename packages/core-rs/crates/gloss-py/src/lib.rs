//! PyO3 `abi3-py311` native Python extension (`gloss_core_native`).
//! Releases the Python GIL around every deterministic `gloss-core` call.

use pyo3::exceptions::PyRuntimeError;
use pyo3::prelude::*;
use pyo3::types::PyBytes;

#[pyfunction]
fn version() -> &'static str {
    env!("CARGO_PKG_VERSION")
}

#[pyfunction]
fn invoke_json(py: Python<'_>, op: &str, req_json: &str) -> PyResult<String> {
    let op_owned = op.to_owned();
    let req_owned = req_json.to_owned();
    let res = py.detach(move || gloss_core::invoke_json(&op_owned, &req_owned));
    res.map_err(PyRuntimeError::new_err)
}

#[pyfunction]
fn invoke_bin<'py>(
    py: Python<'py>,
    op: &str,
    meta_json: &str,
    bin_data: &[u8],
) -> PyResult<Bound<'py, PyBytes>> {
    let op_owned = op.to_owned();
    let meta_owned = meta_json.to_owned();
    let data_owned = bin_data.to_vec();
    let res = py.detach(move || gloss_core::invoke_bin(&op_owned, &meta_owned, &data_owned));
    let out = res.map_err(PyRuntimeError::new_err)?;
    Ok(PyBytes::new(py, &out))
}

#[pymodule]
fn gloss_core_native(m: &Bound<'_, PyModule>) -> PyResult<()> {
    m.add_function(wrap_pyfunction!(version, m)?)?;
    m.add_function(wrap_pyfunction!(invoke_json, m)?)?;
    m.add_function(wrap_pyfunction!(invoke_bin, m)?)?;
    Ok(())
}
