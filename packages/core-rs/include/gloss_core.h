#ifndef GLOSS_CORE_H
#define GLOSS_CORE_H

#include <stddef.h>
#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

/**
 * Return NUL-terminated static semantic version string of gloss-core (e.g. "0.1.0").
 */
const char *gloss_core_version(void);

/**
 * Invoke a deterministic gloss-core JSON operator.
 *
 * @param op_ptr   UTF-8 operator name bytes (not required to be NUL-terminated)
 * @param op_len   Byte length of operator name
 * @param req_ptr  UTF-8 JSON request payload bytes
 * @param req_len  Byte length of request payload
 * @param out_ptr  Receives heap-allocated UTF-8 JSON response buffer (must be freed via gloss_core_free)
 * @param out_len  Receives response byte length
 * @return         0 on success, non-zero error code on failure (out_ptr contains UTF-8 error details)
 */
int32_t gloss_core_invoke(
    const uint8_t *op_ptr,
    size_t op_len,
    const uint8_t *req_ptr,
    size_t req_len,
    uint8_t **out_ptr,
    size_t *out_len
);

/**
 * Invoke a deterministic gloss-core binary-direct operator (zero-Base64 transfer for SVG/CSV/CSC/SHA-256).
 *
 * @param op_ptr    UTF-8 operator name bytes
 * @param op_len    Byte length of operator name
 * @param meta_ptr  UTF-8 JSON metadata payload bytes
 * @param meta_len  Byte length of metadata payload
 * @param bin_ptr   Raw input bytes
 * @param bin_len   Byte length of raw input
 * @param out_ptr   Receives heap-allocated response buffer (must be freed via gloss_core_free)
 * @param out_len   Receives response byte length
 * @return          0 on success, non-zero error code on failure
 */
int32_t gloss_core_invoke_bin(
    const uint8_t *op_ptr,
    size_t op_len,
    const uint8_t *meta_ptr,
    size_t meta_len,
    const uint8_t *bin_ptr,
    size_t bin_len,
    uint8_t **out_ptr,
    size_t *out_len
);

/**
 * Free a response buffer previously allocated by gloss_core_invoke or gloss_core_invoke_bin.
 */
void gloss_core_free(uint8_t *ptr, size_t len);

#ifdef __cplusplus
}
#endif

#endif /* GLOSS_CORE_H */
