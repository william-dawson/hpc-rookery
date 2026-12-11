After checking resources and the charge account, render a five-minute
`mi250-shared` job with one node, one rank and one GPU. Run
`srun --ntasks=1 --gpus-per-task=1 hostname`. Verify the terminal state and read
the output. For an MI300A-specific smoke test, choose `mi300-shared` and check
availability before submitting.
