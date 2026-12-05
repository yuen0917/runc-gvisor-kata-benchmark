
#define _GNU_SOURCE

#include <stdio.h>
#include <stdlib.h>
#include <unistd.h>
#include <stdint.h>
#include <fcntl.h>
#include <time.h>
#include <sys/syscall.h>

#define ITERATIONS 1000000L
#define WARMUP 10000L

static int fd_read;
static int fd_write;
static char read_buffer;
static char write_buffer = 'A';

typedef long (*test_function)(void);


/* Explicit system calls */

long test_getpid(void)
{
    return syscall(SYS_getpid);
}

long test_getuid(void)
{
    return syscall(SYS_getuid);
}

long test_read(void)
{
    return syscall(
        SYS_read, fd_read, &read_buffer, 1
    );
}

long test_write(void)
{
    return syscall(
        SYS_write, fd_write, &write_buffer, 1
    );
}


/* Monotonic clock, in nanoseconds */

uint64_t now_ns(void)
{
    struct timespec ts;

    if (clock_gettime(CLOCK_MONOTONIC, &ts) != 0) {
        perror("clock_gettime");
        exit(EXIT_FAILURE);
    }

    return (uint64_t)ts.tv_sec * 1000000000ULL
           + (uint64_t)ts.tv_nsec;
}


/* Execute one system call and validate it */

void checked_call(
    const char *name,
    test_function func,
    int expected_one
)
{
    long ret = func();

    if (ret < 0 || (expected_one && ret != 1)) {
        fprintf(stderr, "%s failed\n", name);
        exit(EXIT_FAILURE);
    }
}


/* Benchmark function */

void benchmark(
    const char *name,
    test_function func,
    int expected_one
)
{
    uint64_t start, end;

    /* Warm-up */
    for (long i = 0; i < WARMUP; i++) {
        checked_call(name, func, expected_one);
    }

    /* Start measurement */
    start = now_ns();

    for (long i = 0; i < ITERATIONS; i++) {
        checked_call(name, func, expected_one);
    }

    /* End measurement */
    end = now_ns();

    double avg_ns =
        (double)(end - start) / ITERATIONS;

    printf("%s,%.3f\n", name, avg_ns);
}


int main(void)
{
    fd_read = open("/dev/zero", O_RDONLY);
    fd_write = open("/dev/null", O_WRONLY);

    if (fd_read < 0 || fd_write < 0) {
        perror("open");
        return EXIT_FAILURE;
    }

    printf("syscall,ns_per_call\n");

    benchmark("getpid", test_getpid, 0);
    benchmark("getuid", test_getuid, 0);
    benchmark("read", test_read, 1);
    benchmark("write", test_write, 1);

    close(fd_read);
    close(fd_write);

    return EXIT_SUCCESS;
}
