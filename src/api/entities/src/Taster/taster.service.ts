import { Injectable, ConflictException, NotFoundException } from '@nestjs/common';
import { PrismaClient } from '@prisma/client';
import { Page, pageQuery } from '../pagination';

@Injectable()
export class TasterService {
  private prisma = new PrismaClient();

  async create(data: { name: string, twitter_handle?: string | null }): Promise<any> {
    return this.prisma.taster.upsert({
      where: { name: data.name },
      update: {},
      // A taster without a handle stores NULL rather than an empty string
      create: { name: data.name, twitter_handle: data.twitter_handle || null },
    });
  }

  async getById(id: string): Promise<any | null> {
    const taster = await this.prisma.taster.findUnique({
      where: { id },
    });

    if (!taster) {
      throw new NotFoundException(`Taster with id ${id} not found`);
    }

    return taster;
  }

  async findAll(page?: string, size?: string): Promise<Page<any>> {
    const q = pageQuery(page, size);
    const [items, total] = await this.prisma.$transaction([
      // Sorted, so every page is the same each time it's asked for
      this.prisma.taster.findMany({ skip: q.skip, take: q.take, orderBy: [{ name: 'asc' }, { id: 'asc' }] }),
      this.prisma.taster.count(),
    ]);
    return { items, total, page: q.page, size: q.size };
  }

  async update(id: string, data: { name: string, twitter_handle: string }): Promise<any> {
    const existingTaster = await this.prisma.taster.findUnique({
      where: { id },
    });

    if (!existingTaster) {
      throw new NotFoundException(`Taster with id ${id} not found`);
    }

    return this.prisma.taster.update({
      where: { id },
      data,
    });
  }

  async delete(id: string): Promise<void> {
    const existingTaster = await this.prisma.taster.findUnique({
      where: { id },
    });

    if (!existingTaster) {
      throw new NotFoundException(`Taster with id ${id} not found`);
    }

    await this.prisma.taster.delete({
      where: { id },
    });
  }
}
