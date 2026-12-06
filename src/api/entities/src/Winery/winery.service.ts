import { Injectable, ConflictException, NotFoundException   } from '@nestjs/common';
import { PrismaClient } from '@prisma/client';
import { Page, pageQuery } from '../pagination';

@Injectable()
export class WineryService {
  private prisma = new PrismaClient();

  async create(data: { name: string }): Promise<any> {
    return this.prisma.winery.upsert({
      where: { name: data.name },
      update: {},
      create: { name: data.name },
    });
  }
  

  async getById(id: string): Promise<any | null> {
    const winery = await this.prisma.winery.findUnique({
      where: { id },
    });

    if (!winery) {
      throw new NotFoundException(`Winery with id ${id} not found`);
    }

    return winery;
  }

  async findAll(page?: string, size?: string): Promise<Page<any>> {
    const q = pageQuery(page, size);
    const [items, total] = await this.prisma.$transaction([
      // Sorted, so every page is the same each time it's asked for
      this.prisma.winery.findMany({ skip: q.skip, take: q.take, orderBy: [{ name: 'asc' }, { id: 'asc' }] }),
      this.prisma.winery.count(),
    ]);
    return { items, total, page: q.page, size: q.size };
  }

  async update(id: string, data: { name: string }): Promise<any> {
    const existingWinery = await this.prisma.winery.findUnique({
      where: { id },
    });

    if (!existingWinery) {
      throw new NotFoundException(`Winery with id ${id} not found`);
    }

    return this.prisma.winery.update({
      where: { id },
      data,
    });
  }

  async delete(id: string): Promise<void> {
    const existingWinery = await this.prisma.winery.findUnique({
      where: { id },
    });

    if (!existingWinery) {
      throw new NotFoundException(`Winery with id ${id} not found`);
    }

    await this.prisma.winery.delete({
      where: { id },
    });
  }
}
