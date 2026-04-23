#!/usr/bin/env python3
"""
私有图像数据整合池 - 主入口
PRD-DATAPOOL-v1.2
"""
import sys
import click
from pathlib import Path

# 确保src在路径中
sys.path.insert(0, str(Path(__file__).parent))

from src.utils.config import load_config
from src.utils.logger import setup_logger
from src.pipeline import PoolPipeline
from src.merge import DatasetMerger


@click.group()
@click.option("--config", default="config.yaml", help="配置文件路径")
@click.option("--data-root", default=None, help="数据根目录（覆盖配置）")
@click.pass_context
def cli(ctx, config, data_root):
    """私有图像数据整合池 v1.2 - 按类别独立管理图像数据集"""
    cfg = load_config(config)
    if data_root:
        cfg["data_root"] = data_root
    ctx.ensure_object(dict)
    ctx.obj["config"] = cfg
    ctx.obj["logger"] = setup_logger("main", cfg)


@cli.command()
@click.option("--pool", required=True, help="类别池名称，如 fire / hardhat / vest")
@click.option("--phase", default="all", type=click.Choice(["all", "1", "2", "3", "4"]),
              help="执行阶段 (all=全流程, 1=接入, 2=过滤, 3=映射拆分, 4=输出)")
@click.option("--resume/--no-resume", default=True, help="是否断点续传")
@click.option("--workers", default=None, type=int, help="并发进程数（覆盖配置）")
@click.pass_context
def run(ctx, pool, phase, resume, workers):
    """运行指定类别池的处理 pipeline"""
    cfg = ctx.obj["config"]
    logger = ctx.obj["logger"]
    
    if workers:
        cfg["concurrency"]["max_workers"] = workers

    pipeline = PoolPipeline(pool_name=pool, config=cfg, logger=logger)

    if phase == "all":
        pipeline.run_all(resume=resume)
    elif phase == "1":
        pipeline.run_phase1(resume=resume)
    elif phase == "2":
        pipeline.run_phase2()
    elif phase == "3":
        pipeline.run_phase3()
    elif phase == "4":
        pipeline.run_phase4()

    logger.info(f"[{pool}] Pipeline 完成，阶段={phase}")


@cli.command()
@click.option("--pools", required=True, multiple=True, help="参与合并的类别池（可多次指定）")
@click.option("--output-dir", default=None, help="合并输出目录")
@click.pass_context
def merge(ctx, pools, output_dir):
    """跨类别合并，构建多类联合训练集"""
    cfg = ctx.obj["config"]
    logger = ctx.obj["logger"]

    merger = DatasetMerger(config=cfg, logger=logger)
    merger.merge(list(pools), output_dir=output_dir)
    logger.info(f"合并完成: {pools}")


@cli.command()
@click.option("--pool", required=True, help="类别池名称")
@click.pass_context
def status(ctx, pool):
    """查看指定类别池的处理状态"""
    cfg = ctx.obj["config"]
    pipeline = PoolPipeline(pool_name=pool, config=cfg)
    pipeline.print_status()


@cli.command()
@click.option("--pool", required=True, help="类别池名称")
@click.pass_context
def report(ctx, pool):
    """生成/刷新指定类别池的分布报告"""
    cfg = ctx.obj["config"]
    logger = ctx.obj["logger"]
    pipeline = PoolPipeline(pool_name=pool, config=cfg, logger=logger)
    pipeline.generate_report()


if __name__ == "__main__":
    cli()
