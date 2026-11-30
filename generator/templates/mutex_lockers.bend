# Each handle keeps the actual native specialization and a concrete mutex type.
def QMutexLocker.new(mutex: Maybe<&2, QMutex>) -> Action(QMutexLocker):
  QMutexLocker.new__QMutex(mutex)

def QRecursiveMutexLocker.new(mutex: Maybe<&2, QRecursiveMutex>) -> Action(QRecursiveMutexLocker):
  QMutexLocker.new__QRecursiveMutex(mutex)
