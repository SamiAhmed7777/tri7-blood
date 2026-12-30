#include <stddef.h>
#include <stdint.h>

extern void hash9(const uint8_t *in, size_t length, uint8_t out[32]);

int32_t tri_header_id(const uint8_t *in, size_t n, uint8_t *out, size_t cap) {
    if (in == NULL || n != 80 || out == NULL || cap != 32) return 0;
    hash9(in, n, out);
    return 1;
}
