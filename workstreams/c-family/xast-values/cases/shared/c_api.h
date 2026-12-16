#ifndef VF_C_API_H
#define VF_C_API_H

#ifdef __cplusplus
extern "C" {
#endif

typedef struct vf_point {
    int first;
    int second;
} vf_point;

typedef int (*vf_callback)(int, int);
typedef void (*vf_writer)(void *, int);
vf_point vf_swap(vf_point p);
void vf_split(int left, int right, int *first, int *second);
int vf_apply(vf_callback callback, int a, int b);
void vf_write(vf_writer callback, void *context, int n);
int vf_select_c(int a, int b);
int vf_select_cpp(int a, int b);
int vf_external_count(int delta);
void vf_reset_count(int value);
int vf_read_count(void);

#ifdef __cplusplus
}
#endif
#endif
