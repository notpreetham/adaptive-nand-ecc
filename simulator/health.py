def calculate_health(cycles, max_cycles=1000):
    health = 1 - (cycles / max_cycles)

    if health < 0:
        health = 0

    return health